# s7fe-yupik-kernel (Yupik Pro)

Suite de parches quirúrgicos autoverificables, CI reproducible y scripts de flash/rollback para el kernel custom **5.4.254-qgki** de la **Samsung Galaxy Tab S7 FE Wi-Fi (`SM-T733` / `SM7325 Yupik`, 4 GB RAM, One UI 6.1 `T733XXS9DYF1`)**.

## Reglas ABI/KMI Críticas (No Romper)

Para conservar compatibilidad 1:1 con los **55 módulos `.ko` stock** en `/vendor/lib/modules` (`wlan`, `focaltech_ts_ft820x`, `cs35l45`, `camera`, `stm32_pogo`, etc.):

1. **Compilador exacto:** Samsung Clang `11.0.2 (6877366 / r383902b1)` + `CONFIG_LTO_CLANG=y` + `CONFIG_THINLTO=y`.
2. **Vermagic exacto sin `+`:** `5.4.254-qgki-28692233-abT733XXS9DYF1` (`CONFIG_LOCALVERSION_AUTO` desactivado y `scripts/setlocalversion` parcheado).
3. **`vendor_boot` DTB stock intacto:** NO flashear `yupik.dtb` sobre `vendor_boot`; mantener el DTB stock GMU-fused (`speed-bin=117`). Solo se inyecta `Image` dentro de `boot`.
4. **Opciones Kconfig protegidas (nunca desactivar):** `CONFIG_AUDITSYSCALL=y`, `CONFIG_FTRACE=y` y `CONFIG_F2FS_SEC_BLOCK_OPERATIONS_DEBUG=y` alteran el layout de structs usados por los `.ko` stock.

El workflow [`.github/workflows/build-s7fe-kernel.yml`](.github/workflows/build-s7fe-kernel.yml) aplica gates obligatorios de `.config`, compilador y `utsrelease.h` antes de empaquetar o publicar artefactos.

## Qué Incluye Yupik Pro v3.6 (`apply_s7fe_patches.py`)

- **ABI/KMI y KCFI seguros:** vermagic exacto sin `+`, `check_version()` compatible con `.ko` stock bajo ThinLTO y `handle_cfi_failure()` sin panic cross-module preservando símbolos.
- **Cero overhead oculto:** fastpath real en syscalls ARM64 (`audit_alloc` sin `TIF_SYSCALL_AUDIT` ni slab `audit_context` + `auditsc`), `sec_debug_sched_log`, Samsung FIVE/PROCA/DEFEX, `lpm_levels.sleep_disabled=0` desde ms 0, `msm_rtb` desactivado (`+1 MB` DMA) e `ipc_logging` silenciado sin `kmalloc` residual preservando `EXPORT_SYMBOL`.
- **Memoria 4 GB LPDDR4X y bloque:** `watermark_boost_factor=0`, `slub_max_order=0`, ZRAM por defecto en `lz4`, `blk-mq` sin `QUEUE_FLAG_IO_STAT` y `DIRECT_RECLAIM_FILE_PAGES_ONLY` desactivado.
- **GPU, Touch y Red/Crypto:** Adreno 642L `interval_timeout=58ms`, `spi-msm-geni` con `spi->rt=true` (SCHED_FIFO para Touch FT8203 `spi1`), `FQ + BBR`, Power-Efficient WQ, PSI activo (`CONFIG_CMDLINE=""`), Crypto ARMv8.2 CE/NEON (`GHASH`, `AES`, `SHA512`, `ChaCha20`, `NHPoly1305`) y dieta de debug KMI-safe sin warnings de override.

## Uso

### 1. Compilar / Publicar en GitHub Actions
- Cada push/PR a `main` valida sintaxis de parches/scripts, ejecuta la compilación completa con `ccache` (`CCACHE_DEPEND=true`) y los gates ABI/KMI usando SHAs fijados para kernel base (`ssch71`), Clang `6877366` (`prorooter007`) y netfilter case-sensitive (`Simon1511`).
- Al crear un tag `v*` (o lanzar `workflow_dispatch` con `release_tag`), CI publica una **GitHub Release** permanente con `Image`, `yupik.dtb`, `dtbo.img`, `utsrelease.txt` y `SHA256SUMS.txt`.

### 2. Instalar (Magisk-Preserving, DTB Stock Intacto)
Descargar los artefactos de la Release en `dist_v36/` y ejecutar:

```bash
./flashear_kernel_seguro_s7fe.sh [ADB_SERIAL] ./dist_v36
```

El script autodetecta el dispositivo ADB y el último `dist_v*` si se omiten argumentos, valida `SHA256SUMS.txt` y `utsrelease.txt`, respalda el `boot` actual, verifica `ramdisk.cpio` de **Magisk 30.7**, valida tamaño y SHA256 post-escritura en `/dev/block/by-name/boot` (con rollback automático ante error) y no toca `vendor_boot`.

### 3. Rollback Instantáneo a Stock
Restaura `boot.img` y `vendor_boot.img` desde tu carpeta de respaldo stock (por defecto `./backup_stock`):

```bash
./restaurar_kernel_stock_s7fe.sh [ADB_SERIAL] /ruta/a/backup_stock
```

## Estructura del Repositorio

- `apply_s7fe_patches.py`: parcheador autoverificable (falla rápido si cambia cualquier anchor upstream).
- `.github/workflows/build-s7fe-kernel.yml`: pipeline CI con upstreams fijados por SHA, `ccache`, gates ABI/KMI y publicación automática de Releases.
- `flashear_kernel_seguro_s7fe.sh`: instalador seguro sobre `boot` conservando Magisk y DTB stock.
- `restaurar_kernel_stock_s7fe.sh`: restauración de respaldo stock `T733XXS9DYF1`.
- `CHANGELOG.md`: historial de versiones `v3.1` a `v3.6`.
- `LICENSE`: GNU General Public License v2.0 (`GPL-2.0`).
