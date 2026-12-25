## Resumen del cambio
- Qué parche, config o script se modifica y por qué.

## Checklist ABI/KMI (Obligatorio)
- [ ] Compilado con Samsung Clang `11.0.2 (6877366)` + `CONFIG_THINLTO=y`.
- [ ] Vermagic exacto sin `+`: `5.4.254-qgki-28692233-abT733XXS9DYF1`.
- [ ] NO desactiva `CONFIG_AUDITSYSCALL`, `CONFIG_FTRACE` ni `CONFIG_F2FS_SEC_BLOCK_OPERATIONS_DEBUG`.
- [ ] No modifica `vendor_boot` ni el DTB stock GMU-fused (`speed-bin=117`).
- [ ] CI (`build-kernel`) en verde y `CHANGELOG.md` actualizado si aplica.
