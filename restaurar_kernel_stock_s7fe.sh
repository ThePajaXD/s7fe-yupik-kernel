#!/bin/bash
# Restauración Instantánea a Kernel Stock T733XXS9DYF1 desde respaldo local (boot.img + vendor_boot.img)
set -euo pipefail
SERIAL="${1:-$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')}"
BACKUP_DIR="${2:-$(cd "$(dirname "$0")" && pwd)/backup_stock}"
if [ -z "$SERIAL" ]; then
  echo "Uso: $0 [ADB_SERIAL] [BACKUP_DIR]"
  echo "Error: No se detectó ningún dispositivo ADB conectado."
  exit 1
fi
for req in boot.img vendor_boot.img; do
  if [ ! -f "$BACKUP_DIR/$req" ]; then
    echo "Error: Falta $BACKUP_DIR/$req"
    exit 1
  fi
done
ADB="adb -s $SERIAL"

echo "=== Restaurando boot.img, vendor_boot.img y dtbo.img de respaldo ($BACKUP_DIR) ==="
$ADB push "$BACKUP_DIR/boot.img" /data/local/tmp/restore_boot.img
$ADB push "$BACKUP_DIR/vendor_boot.img" /data/local/tmp/restore_vendor_boot.img
$ADB shell su -c '
dd if=/data/local/tmp/restore_boot.img of=/dev/block/by-name/boot bs=1048576 conv=fsync &&
dd if=/data/local/tmp/restore_vendor_boot.img of=/dev/block/by-name/vendor_boot bs=1048576 conv=fsync &&
sync && echo "=== STOCK KERNEL RESTAURADO CON ÉXITO ==="
'
