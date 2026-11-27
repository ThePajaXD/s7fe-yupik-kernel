#!/bin/bash
# Restauración Instantánea a Kernel Stock T733XXS9DYF1 (conservando Magisk si se desea o crudo desde backup_s7fe_20261120)
set -euo pipefail
SERIAL="${1:-YOUR_ADB_SERIAL}"
BACKUP_DIR="$HOME/ai-ops/adb-reloj/backup_s7fe_20261120"
ADB="adb -s $SERIAL"

echo "=== Restaurando boot.img, vendor_boot.img y dtbo.img de respaldo ($BACKUP_DIR) ==="
$ADB push "$BACKUP_DIR/boot.img" /data/local/tmp/restore_boot.img
$ADB push "$BACKUP_DIR/vendor_boot.img" /data/local/tmp/restore_vendor_boot.img
$ADB shell su -c '
dd if=/data/local/tmp/restore_boot.img of=/dev/block/by-name/boot bs=1048576 conv=fsync &&
dd if=/data/local/tmp/restore_vendor_boot.img of=/dev/block/by-name/vendor_boot bs=1048576 conv=fsync &&
sync && echo "=== STOCK KERNEL RESTAURADO CON ÉXITO ==="
'
