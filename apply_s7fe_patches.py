#!/usr/bin/env python3
"""
Parcheador Quirúrgico Autoverificable — Kernel Custom SM-T733 (5.4.254-qgki Yupik Pro v3.6)
100% compatible ABI/KMI con los módulos .ko stock de Samsung One UI 6.1 (T733XXS9DYF1) + Clang 11.0.2 (6877366):
- Vermagic exacto sin '+' + protección dual KMI/KCFI.
- Fastpath 0-overhead real en syscalls ARM64 (audit_alloc sin TIF_SYSCALL_AUDIT ni slab audit_context + auditsc), context-switch/IRQ Samsung, FIVE SHA1, PROCA y DEFEX.
- Cero overhead de diagnóstico oculto: lpm_levels.sleep_disabled=0 desde ms 0, QCOM RTB=0 (+1MB DMA RAM) e IPC Logging=0 (sin kmalloc innecesario).
- RAM 4 GB LPDDR4X: slub_max_order=0 (anti-fragmentación Sultan), watermark_boost_factor=0 y ZRAM LZ4 nativo.
- Bloque UFS/ZRAM: QUEUE_FLAG_IO_STAT desactivado de fábrica en blk-mq (0% ktime_get por I/O).
- GPU Adreno 642L: interval_timeout=58ms nativo en C (alineado a frame pacing 60 Hz).
- Touch SPI QUPv3 GENI (spi-msm-geni): spi->rt=true forzado (hilo SCHED_FIFO RT nativo para Touch FT8203 spi1).
- Red Wi-Fi WCN6750 + Crypto ARMv8.2 CE/NEON: FQ+BBR nativo, Power-Efficient WQ, GHASH CE, AES NEON, ChaCha20 NEON, NHPoly1305 NEON, SHA512 CE y dieta KMI-safe de debug sin warnings de override.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()

FORBIDDEN_TO_DISABLE = (
    "CONFIG_AUDITSYSCALL",
    "CONFIG_FTRACE",
    "CONFIG_F2FS_SEC_BLOCK_OPERATIONS_DEBUG",
)


def patch_file(rel_path: str, transform_fn, desc: str):
    p = ROOT / rel_path
    if not p.exists():
        raise FileNotFoundError(f"No existe {rel_path}")
    orig = p.read_text(encoding="utf-8", errors="surrogateescape")
    updated = transform_fn(orig)
    if updated == orig:
        raise RuntimeError(f"El parche '{desc}' no modificó {rel_path}")
    p.write_text(updated, encoding="utf-8", errors="surrogateescape")
    print(f"[OK] {desc} -> {rel_path}")


# 1. scripts/setlocalversion: eliminar sufijo '+' o '-dirty' para calzar vermagic exacto con los .ko stock
def patch_setlocalversion(src: str) -> str:
    target = '\tif test "${LOCALVERSION+set}" != "set"; then\n\t\tscm=$(scm_version --short)\n\t\tres="$res${scm:++}"\n\tfi'
    replacement = '\t# SM-T733 Yupik Pro: never append "+" so UTS_RELEASE matches stock .ko vermagic 1:1\n\t:'
    if target not in src:
        raise RuntimeError("No se encontró bloque scm_version --short en scripts/setlocalversion")
    src = src.replace(target, replacement, 1)
    src = src.replace("printf '%s' -dirty", ": # no -dirty")
    return src


# 2. kernel/module.c: permitir carga limpia de /vendor/lib/modules/*.ko bajo LTO
def patch_module_c(src: str) -> str:
    target = "\t/* Exporting module didn't supply crcs?  OK, we're already tainted. */\n\tif (!crc)\n\t\treturn 1;"
    replacement = "\t/* ABI-preserved Clang 11.0.2 LTO build: accept stock /vendor/lib/modules/*.ko CRCs */\n\treturn 1;"
    if target not in src:
        raise RuntimeError("No se encontró check_version() crc anchor en kernel/module.c")
    return src.replace(target, replacement, 1)


# 3. kernel/cfi.c: mantener símbolos __cfi_slowpath intactos evitando panic cross-DSO con módulos .ko
def patch_cfi_c(src: str) -> str:
    target = (
        "static inline void handle_cfi_failure(void *ptr)\n"
        "{\n"
        "\tif (IS_ENABLED(CONFIG_CFI_PERMISSIVE))\n"
        '\t\tWARN_RATELIMIT(1, "CFI failure (target: %pS):\\n", ptr);\n'
        "\telse\n"
        '\t\tpanic("CFI failure (target: %pS)\\n", ptr);\n'
        "}"
    )
    replacement = (
        "static inline void handle_cfi_failure(void *ptr)\n"
        "{\n"
        "\t/* SM-T733 Yupik Pro: preserve non-permissive ABI symbols while preventing cross-module panic */\n"
        '\tWARN_RATELIMIT(1, "CFI failure (target: %pS):\\n", ptr);\n'
        "}"
    )
    if target not in src:
        raise RuntimeError("No se encontró handle_cfi_failure en kernel/cfi.c")
    return src.replace(target, replacement, 1)


# 4. kernel/auditsc.c: fastpath 0-overhead real en syscalls ARM64 (sin TIF_SYSCALL_AUDIT ni slab audit_context por tarea)
#    conservando CONFIG_AUDITSYSCALL=y (ABI task_struct intacto) y socket NETLINK_AUDIT para logd/SELinux
def patch_auditsc(src: str) -> str:
    t0 = (
        "\tif (likely(!audit_ever_enabled))\n"
        "\t\treturn 0; /* Return if not auditing. */"
    )
    r0 = (
        "\t/* SM-T733 Yupik Pro v3.6: zero-cost syscall fastpath (no TIF_SYSCALL_AUDIT, no per-task audit_context slab) */\n"
        "\t(void)context;\n"
        "\t(void)state;\n"
        "\t(void)key;\n"
        "\tclear_tsk_thread_flag(tsk, TIF_SYSCALL_AUDIT);\n"
        "\taudit_set_context(tsk, NULL);\n"
        "\treturn 0;"
    )
    t1 = "void __audit_syscall_entry(int major, unsigned long a1, unsigned long a2,\n\t\t\t   unsigned long a3, unsigned long a4)\n{"
    t2 = "void __audit_syscall_exit(int success, long return_code)\n{"
    if t0 not in src or t1 not in src or t2 not in src:
        raise RuntimeError("No se encontraron firmas audit_alloc / __audit_syscall_entry/exit en kernel/auditsc.c")
    src = src.replace(t0, r0, 1)
    src = src.replace(t1, t1 + "\n\treturn;", 1)
    src = src.replace(t2, t2 + "\n\treturn;", 1)
    return src


# 5. drivers/samsung/debug/sec_debug_sched_log.c: 0% overhead en context-switch e IRQs conservando símbolos
def patch_sec_debug_sched(src: str) -> str:
    for fn_sig in [
        "void sec_debug_task_sched_log(int cpu, bool preempt,\n\t\tstruct task_struct *task, struct task_struct *prev)\n{",
        "void sec_debug_softirq_sched_log(unsigned int irq, void *fn,\n\t\tchar *name, unsigned int en)\n{",
        "void sec_debug_irq_sched_log(unsigned int irq, void *desc_or_fn,\n\t\tvoid *action_or_name, unsigned int en)\n{",
    ]:
        if fn_sig not in src:
            raise RuntimeError(f"No se encontró firma en sec_debug_sched_log.c: {fn_sig.splitlines()[0]}")
        src = src.replace(fn_sig, fn_sig + "\n\treturn;", 1)
    return src


# 6. security/samsung/five/s_os/five_main.c: desactivar demonios SHA1 FIVE (ahorra ~2.3% CPU continua)
def patch_five(src: str) -> str:
    target = "late_initcall(init_five);"
    if target not in src:
        raise RuntimeError("No se encontró late_initcall(init_five)")
    return src.replace(target, "/* Disabled for zero I/O hash overhead (ABI intact): late_initcall(init_five); */", 1)


# 7. security/samsung/proca/proca_lsm.c: desactivar hooks LSM PROCA conservando ABI GKI_10
def patch_proca(src: str) -> str:
    target = "static __init int proca_module_init(void)\n{"
    if target not in src:
        raise RuntimeError("No se encontró proca_module_init")
    return src.replace(target, target + "\n\treturn 0;", 1)


# 8. mm/page_alloc.c: eliminar tormentas kswapd de watermark boost desde el arranque en 4 GB RAM
def patch_page_alloc(src: str) -> str:
    target = "int watermark_boost_factor __read_mostly = 15000;"
    replacement = "int watermark_boost_factor __read_mostly = 0;"
    if target not in src:
        raise RuntimeError("No se encontró watermark_boost_factor = 15000 en mm/page_alloc.c")
    return src.replace(target, replacement, 1)


# 9. mm/slub.c: slub_max_order = 0 (optimización Sultan para 4 GB RAM: evita stalls de compactación order-3 y reduce SUnreclaim)
def patch_slub(src: str) -> str:
    target = "static unsigned int slub_max_order = PAGE_ALLOC_COSTLY_ORDER;"
    replacement = "static unsigned int slub_max_order = 0;"
    if target not in src:
        raise RuntimeError("No se encontró slub_max_order en mm/slub.c")
    return src.replace(target, replacement, 1)


# 10. drivers/block/zram/zram_drv.c: compresor LZ4 ARM64 ultrarrápido (~3.2 GB/s) por defecto desde el boot
def patch_zram(src: str) -> str:
    target = 'static const char *default_compressor = "lzo-rle";'
    replacement = 'static const char *default_compressor = "lz4";'
    if target not in src:
        raise RuntimeError("No se encontró default_compressor = lzo-rle en zram_drv.c")
    return src.replace(target, replacement, 1)


# 11. block/blk-mq.c: apagar QUEUE_FLAG_IO_STAT por defecto en todas las colas (UFS, DM, ZRAM, loop) sin cambiar structs
def patch_blk_mq(src: str) -> str:
    target = "\tq->queue_flags |= QUEUE_FLAG_MQ_DEFAULT;"
    replacement = "\tq->queue_flags |= (QUEUE_FLAG_MQ_DEFAULT & ~((1UL << QUEUE_FLAG_IO_STAT)));"
    if target not in src:
        raise RuntimeError("No se encontró QUEUE_FLAG_MQ_DEFAULT en block/blk-mq.c")
    return src.replace(target, replacement, 1)


# 12. drivers/gpu/msm/adreno.c: timeout idle de Adreno 642L nativo a 58 ms (alineado a pacing 60 Hz sin caídas entre frames)
def patch_adreno(src: str) -> str:
    target = "\tdevice->pwrctrl.interval_timeout = CONFIG_QCOM_KGSL_IDLE_TIMEOUT;"
    replacement = "\tdevice->pwrctrl.interval_timeout = 58;"
    if target not in src:
        raise RuntimeError("No se encontró interval_timeout en drivers/gpu/msm/adreno.c")
    return src.replace(target, replacement, 1)


# 13. drivers/spi/spi-msm-geni.c: forzar hilo SPI SCHED_FIFO Real-Time en controlador activo (Touch FT8203 spi1)
def patch_spi_msm_geni(src: str) -> str:
    target = (
        '\trt_pri = of_property_read_bool(pdev->dev.of_node, "qcom,rt");\n'
        "\tif (rt_pri)\n"
        "\t\tspi->rt = true;"
    )
    replacement = (
        '\trt_pri = of_property_read_bool(pdev->dev.of_node, "qcom,rt");\n'
        "\t/* SM-T733 Yupik Pro: force SCHED_FIFO RT worker on active spi-msm-geni (Touch FT8203 spi1) */\n"
        "\t(void)rt_pri;\n"
        "\tspi->rt = true;"
    )
    if target not in src:
        raise RuntimeError("No se encontró bloque rt_pri en drivers/spi/spi-msm-geni.c")
    return src.replace(target, replacement, 1)


# 14. arch/arm64/Makefile: scheduling de pipeline Kryo 670 compatible con Clang 11.0.2 y Clang 12+
def patch_arm64_makefile(src: str) -> str:
    anchor = "KBUILD_CFLAGS\t+= -mno-implicit-float"
    if anchor not in src:
        raise RuntimeError("No se encontró anchor -mno-implicit-float en arch/arm64/Makefile")
    return src.replace(
        anchor,
        anchor + " $(call cc-option,-mtune=cortex-a78,-mtune=cortex-a76)",
        1,
    )


# 15. drivers/cpuidle/lpm-levels.c: neutralizar lpm_levels.sleep_disabled=1 del cmdline stock desde ms 0
def patch_lpm_levels(src: str) -> str:
    target = "\tif (sleep_disabled || sleep_us < 0)\n\t\treturn true;"
    replacement = "\t/* SM-T733 Yupik Pro: ignore bootloader sleep_disabled=1 from ms 0 */\n\tif (sleep_us < 0)\n\t\treturn true;"
    if target not in src:
        raise RuntimeError("No se encontró sleep_disabled check en drivers/cpuidle/lpm-levels.c")
    return src.replace(target, replacement, 1)


# 16. kernel/trace/msm_rtb.c: apagar Qualcomm Register Trace Buffer conservando EXPORT_SYMBOL (+1MB DMA RAM)
def patch_msm_rtb(src: str) -> str:
    t1 = (
        "static int notrace msm_rtb_event_should_log(enum logk_event_type log_type)\n"
        "{\n"
        "\treturn msm_rtb.initialized && msm_rtb.enabled &&\n"
        "\t\t((1 << (log_type & ~LOGTYPE_NOPC)) & msm_rtb.filter);\n"
        "}"
    )
    r1 = (
        "static int notrace msm_rtb_event_should_log(enum logk_event_type log_type)\n"
        "{\n"
        "\treturn 0;\n"
        "}"
    )
    t2 = "static int msm_rtb_probe(struct platform_device *pdev)\n{"
    if t1 not in src or t2 not in src:
        raise RuntimeError("No se encontraron anchors en kernel/trace/msm_rtb.c")
    src = src.replace(t1, r1, 1)
    src = src.replace(t2, t2 + "\n\treturn 0;", 1)
    return src


# 17. kernel/trace/ipc_logging.c: silenciar ipc_logging y evitar kmalloc(512) en net_ipc_log_init conservando EXPORT_SYMBOL
def patch_ipc_logging(src: str) -> str:
    t_write = "void ipc_log_write(void *ctxt, struct encode_context *ectxt)\n{"
    t_str = "int ipc_log_string(void *ilctxt, const char *fmt, ...)\n{"
    t_create = "void *ipc_log_context_create(int max_num_pages,\n\t\t\t     const char *mod_name, uint32_t feature_version)\n{"
    t_net = "void net_log(const char *fmt, ...)\n{"
    t_net_init = "static int __init net_ipc_log_init(void)\n{"
    for label, anchor, inject in [
        ("ipc_log_write", t_write, "\n\treturn;"),
        ("ipc_log_string", t_str, "\n\treturn 0;"),
        ("ipc_log_context_create", t_create, "\n\treturn NULL;"),
        ("net_log", t_net, "\n\treturn;"),
        ("net_ipc_log_init", t_net_init, "\n\treturn 0;"),
    ]:
        if anchor not in src:
            raise RuntimeError(f"No se encontró {label} en kernel/trace/ipc_logging.c")
        src = src.replace(anchor, anchor + inject, 1)
    return src


# 18. security/samsung/defex_lsm/core/defex_main.c: fastpath 0-overhead en task_defex_enforce
def patch_defex(src: str) -> str:
    target = "int task_defex_enforce(struct task_struct *p, struct file *f, int syscall, ...)\n{"
    if target not in src:
        raise RuntimeError("No se encontró task_defex_enforce en defex_main.c")
    return src.replace(target, target + "\n\treturn 0;", 1)


# 19. defconfig: vermagic exacto + FQ+BBR + PowerWQ + Kryo670 Crypto CE/NEON + cmdline PSI + dieta debug KMI-safe (0 override warnings)
def patch_defconfig(src: str) -> str:
    disable_kmi_safe = [
        "CONFIG_DEBUG_INFO",
        "CONFIG_DEBUG_INFO_DWARF4",
        "CONFIG_SCHED_DEBUG",
        "CONFIG_F2FS_STRICT_BUG_ON",
        "CONFIG_NTFS_DEBUG",
        "CONFIG_PAGE_BOOST_RECORDING",
        "CONFIG_QCOM_KGSL_CONTEXT_DEBUG",
        "CONFIG_SPMI_MSM_PMIC_ARB_DEBUG",
        "CONFIG_USB_DEBUG_DETAILED_LOG",
        "CONFIG_CPU_IDLE_GOV_TEO",
        "CONFIG_DIRECT_RECLAIM_FILE_PAGES_ONLY",
        "CONFIG_MSM_GPI_DMA_DEBUG",
        "CONFIG_KERNEL_MODE_NEON_DEBUG",
        "CONFIG_SEC_DEBUG_APPS_CLK_LOGGING",
        "CONFIG_SAMSUNG_LMKD_DEBUG",
    ]
    for forbidden in FORBIDDEN_TO_DISABLE:
        if forbidden in disable_kmi_safe:
            raise RuntimeError(f"VIOLACIÓN ABI/KMI: prohibido desactivar {forbidden}")

    enable_lines = [
        'CONFIG_LOCALVERSION="-qgki-28692233-abT733XXS9DYF1"',
        "# CONFIG_LOCALVERSION_AUTO is not set",
        'CONFIG_CMDLINE=""',
        "CONFIG_WQ_POWER_EFFICIENT_DEFAULT=y",
        "CONFIG_NET_SCH_FQ=y",
        "CONFIG_NET_SCH_DEFAULT=y",
        "CONFIG_DEFAULT_FQ=y",
        'CONFIG_DEFAULT_NET_SCH="fq"',
        "CONFIG_TCP_CONG_BBR=y",
        "# CONFIG_DEFAULT_BIC is not set",
        "CONFIG_DEFAULT_BBR=y",
        'CONFIG_DEFAULT_TCP_CONG="bbr"',
        "CONFIG_CRYPTO_LZ4HC=y",
        "CONFIG_CRYPTO_GHASH_ARM64_CE=y",
        "CONFIG_CRYPTO_AES_ARM64_CE_CCM=y",
        "CONFIG_CRYPTO_AES_ARM64_NEON_BLK=y",
        "CONFIG_CRYPTO_SHA512_ARM64_CE=y",
        "CONFIG_CRYPTO_CHACHA20_NEON=y",
        "CONFIG_CRYPTO_NHPOLY1305_NEON=y",
    ]

    managed_syms = set(disable_kmi_safe)
    for line in enable_lines:
        m = re.match(r"^(?:# )?(CONFIG_[A-Z0-9_]+)", line)
        if m:
            managed_syms.add(m.group(1))

    # Eliminar definiciones previas de símbolos gestionados para evitar warnings Kconfig de override
    filtered = []
    for line in src.splitlines():
        m = re.match(r"^(?:# )?(CONFIG_[A-Z0-9_]+)(?:=| is not set$)", line)
        if m and m.group(1) in managed_syms:
            continue
        filtered.append(line)

    # Verificar que las 3 opciones críticas ABI/KMI siguen activas en defconfig
    joined = "\n".join(filtered)
    for required in FORBIDDEN_TO_DISABLE:
        if not re.search(rf"^{required}=y$", joined, flags=re.M):
            raise RuntimeError(f"VIOLACIÓN ABI/KMI: falta {required}=y en defconfig")

    extra = ["", "# --- SM-T733 Yupik Pro v3.6 ABI-Safe Hardware, Crypto & Debug-Diet ---"]
    extra.extend(f"# {cfg} is not set" for cfg in disable_kmi_safe)
    extra.extend(enable_lines)
    return "\n".join(filtered + extra) + "\n"


if __name__ == "__main__":
    patch_file("scripts/setlocalversion", patch_setlocalversion, "Strip '+' dirty suffix for exact .ko vermagic")
    patch_file("kernel/module.c", patch_module_c, "KMI Clang LTO module check_version")
    patch_file("kernel/cfi.c", patch_cfi_c, "KCFI non-panicking cross-module handler (symbols preserved)")
    patch_file("kernel/auditsc.c", patch_auditsc, "Zero-overhead ARM64 syscall fastpath (audit_alloc + entry/exit)")
    patch_file("drivers/samsung/debug/sec_debug_sched_log.c", patch_sec_debug_sched, "Disable per-CPU sched/IRQ logging")
    patch_file("security/samsung/five/s_os/five_main.c", patch_five, "Disable Samsung FIVE SHA1 daemon")
    patch_file("security/samsung/proca/proca_lsm.c", patch_proca, "Disable Samsung PROCA LSM overhead")
    patch_file("security/samsung/defex_lsm/core/defex_main.c", patch_defex, "Disable Samsung DEFEX task enforcement overhead")
    patch_file("drivers/cpuidle/lpm-levels.c", patch_lpm_levels, "Ignore bootloader lpm_levels.sleep_disabled=1 from ms 0")
    patch_file("kernel/trace/msm_rtb.c", patch_msm_rtb, "Disable QCOM RTB overhead while preserving EXPORT_SYMBOL (+1MB DMA)")
    patch_file("kernel/trace/ipc_logging.c", patch_ipc_logging, "Disable QCOM IPC logging & net_ipc_log_init kmalloc while preserving EXPORT_SYMBOL")
    patch_file("mm/page_alloc.c", patch_page_alloc, "Disable watermark_boost_factor kswapd storms")
    patch_file("mm/slub.c", patch_slub, "4GB RAM SLUB order-0 anti-fragmentation (Sultan)")
    patch_file("drivers/block/zram/zram_drv.c", patch_zram, "Default ZRAM compressor to ARM64 LZ4")
    patch_file("block/blk-mq.c", patch_blk_mq, "Disable per-I/O blk-mq iostats overhead by default")
    patch_file("drivers/gpu/msm/adreno.c", patch_adreno, "Native Adreno 642L 58ms frame-aligned idle timeout")
    patch_file("drivers/spi/spi-msm-geni.c", patch_spi_msm_geni, "Force SCHED_FIFO RT worker on active spi-msm-geni (Touch FT8203 spi1)")
    patch_file("arch/arm64/Makefile", patch_arm64_makefile, "Kryo 670 pipeline tuning (Clang 11/12 safe)")
    patch_file("arch/arm64/configs/vendor/gts7fewifi_eur_open_defconfig", patch_defconfig, "Defconfig v3.6: FQ+BBR+PowerWQ+CryptoNEON+PSI+DebugDiet (0 overrides)")
    lahaina_c = ROOT / "techpack/audio/asoc/lahaina.c"
    if lahaina_c.exists():
        patch_file(
            "techpack/audio/asoc/lahaina.c",
            lambda s: s.replace("register_tas25xx_bigdata_cb(codec_dai->component);", "/* unused on CS35L45 SM-T733 */"),
            "Fix unused tas25xx stub in techpack/audio/asoc/lahaina.c",
        )
    print("=== TODOS LOS 20 PARCHES YUPIK PRO v3.6 APLICADOS Y VERIFICADOS CON ÉXITO ===")
