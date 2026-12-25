# Changelog

Historial de versiones de **Yupik Pro** para Samsung Galaxy Tab S7 FE Wi-Fi (`SM-T733` / `T733XXS9DYF1`).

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
