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

ADB=(adb -s "$SERIAL")
if [ "$("${ADB[@]}" get-state 2>/dev/null | tr -d '\r')" != "device" ]; then
  echo "Error: Dispositivo ADB '$SERIAL' no está en estado 'device'."
  exit 1
fi

echo "=== Subiendo boot.img y vendor_boot.img de respaldo ($BACKUP_DIR) ==="
"${ADB[@]}" push "$BACKUP_DIR/boot.img" /data/local/tmp/restore_boot.img
"${ADB[@]}" push "$BACKUP_DIR/vendor_boot.img" /data/local/tmp/restore_vendor_boot.img

SU_BIN=$("${ADB[@]}" shell 'if [ -x /debug_ramdisk/su ]; then echo /debug_ramdisk/su; else command -v su; fi' | tr -d '\r')
if [ -z "$SU_BIN" ]; then
  echo "Error: No se encontró binario su en el dispositivo."
  exit 1
fi

"${ADB[@]}" shell "$SU_BIN" <<'ROOTEOF'
set -eu
for pair in "restore_boot.img:boot" "restore_vendor_boot.img:vendor_boot"; do
  IMG="/data/local/tmp/${pair%%:*}"
  DEV="/dev/block/by-name/${pair##*:}"
  [ -f "$IMG" ] || { echo "Error: Falta $IMG"; exit 1; }
  [ -e "$DEV" ] || { echo "Error: Falta $DEV"; exit 1; }
  IMG_SZ=$(wc -c < "$IMG")
  PART_SZ=$(blockdev --getsize64 "$DEV")
  if [ "$IMG_SZ" -le 1000000 ] || [ "$IMG_SZ" -gt "$PART_SZ" ]; then
    echo "Error: Tamaño inválido para $IMG ($IMG_SZ bytes; partición=$PART_SZ bytes)"
    exit 1
  fi
  EXP_SHA=$(sha256sum "$IMG" | awk '{print $1}')
  dd if="$IMG" of="$DEV" bs=1048576 conv=fsync status=none
  sync
  ACT_SHA=$(head -c "$IMG_SZ" "$DEV" | sha256sum | awk '{print $1}')
  if [ "$EXP_SHA" != "$ACT_SHA" ]; then
    echo "Error CRÍTICO: verificación SHA256 falló en $DEV"
    exit 1
  fi
  echo "[OK] $DEV restaurado y verificado ($IMG_SZ bytes)"
done
echo "=== STOCK KERNEL RESTAURADO Y VERIFICADO CON ÉXITO ==="
ROOTEOF
