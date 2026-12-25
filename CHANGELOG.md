# Changelog

Historial de versiones de **Yupik Pro** para Samsung Galaxy Tab S7 FE Wi-Fi (`SM-T733` / `T733XXS9DYF1`).

## [v3.6] - 2026-12-25
- **Syscalls ARM64 y RAM (`kernel/auditsc.c`):** `audit_alloc()` limpia `TIF_SYSCALL_AUDIT` y evita asignar `struct audit_context` por hilo (~3,200 tareas sin slab extra ni desvío a slow-path por syscall), conservando `CONFIG_AUDITSYSCALL=y` (ABI intacto) y `NETLINK_AUDIT`.
- **Limpieza `ipc_logging` (`kernel/trace/ipc_logging.c`):** `net_ipc_log_init()` retorna `0` evitando `kmalloc(512)` residual con `EXPORT_SYMBOL` intactos.
- **Defconfig sin warnings (`apply_s7fe_patches.py`):** deduplicación previa de símbolos gestionados (0 warnings `override: reassigning to symbol` en Kconfig) y aserción interna contra desactivar `AUDITSYSCALL`/`FTRACE`/`F2FS_SEC_BLOCK_OPERATIONS_DEBUG`.
- **Scripts de flash/rollback endurecidos:** verificación automática de `SHA256SUMS.txt`, respaldo pre-flash, comprobación de `ramdisk.cpio` (Magisk), validación contra tamaño real de partición (`blockdev --getsize64`), verificación SHA256 post-escritura con rollback automático en `boot`, soporte `/debug_ramdisk/su` en rollback y eliminación del `sed` heredado sobre `service.sh`.
- **CI endurecido (`build-s7fe-kernel.yml`):** acciones nativas Node 24 (`checkout@v7`, `cache@v6`, `upload-artifact@v7`), `CCACHE_DEPEND=true`, `concurrency`, lint previo de scripts/Python y gate contra warnings de override en `defconfig`.

## [v3.5] - 2026-12-09
- **Touch SPI:** mueve `spi->rt = true` (SCHED_FIFO RT) al controlador activo `drivers/spi/spi-msm-geni.c` para Touch FT8203 (`spi1`).
- **Memoria 4 GB:** elimina parche muerto `VM_EXEC` en `mm/vmscan.c` y desactiva `CONFIG_DIRECT_RECLAIM_FILE_PAGES_ONLY`.
- **Dieta debug KMI-safe:** desactiva `CONFIG_MSM_GPI_DMA_DEBUG`, `CONFIG_KERNEL_MODE_NEON_DEBUG`, `CONFIG_SEC_DEBUG_APPS_CLK_LOGGING` y `CONFIG_SAMSUNG_LMKD_DEBUG`.
- **Crypto ARM64:** habilita `CONFIG_CRYPTO_AES_ARM64_NEON_BLK` y `CONFIG_CRYPTO_NHPOLY1305_NEON`.
- **CI y soporte GitHub:** upstreams fijados por commit SHA, gates duros de ABI/KMI y compilador en `out/.config`, `ccache` persistente, publicación automática de Releases por tag `v*`, `README.md`, `CHANGELOG.md` y templates de issues/PRs.

## [v3.4] - 2026-12-02
- Neutraliza `lpm_levels.sleep_disabled=1` desde ms 0 en `drivers/cpuidle/lpm-levels.c`.
- Desactiva `msm_rtb` (`+1 MB` DMA RAM), `ipc_logging` y `DEFEX` conservando `EXPORT_SYMBOL` para `.ko`.
- `CONFIG_CMDLINE=""` (habilita PSI), Crypto ARM64 CE/NEON (`GHASH`, `AES-CCM`, `SHA512`, `ChaCha20`) y primera dieta de debug KMI-safe.

## [v3.3] - 2026-11-28
- Red `FQ + BBR` por defecto, `slub_max_order=0`, `blk-mq` sin `QUEUE_FLAG_IO_STAT`, Adreno 642L `interval_timeout=58ms` y parche inicial SPI GENI.

## [v3.2] - 2026-11-28
- Compilación con Samsung Clang exacto `11.0.2 (6877366)` + ThinLTO, vermagic exacto sin `+`, KCFI cross-module seguro, `auditsc` 0-overhead, ZRAM LZ4, `watermark_boost_factor=0`, Power-Efficient WQ e instalador Magisk-safe preservando DTB stock GMU-fused.

## [v3.1] - 2026-11-27
- Builder inicial en GitHub Actions, restauración de 24 archivos netfilter por colisión de mayúsculas/minúsculas y scripts base de flash/rollback.
