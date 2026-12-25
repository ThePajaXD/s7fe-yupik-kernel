#!/bin/bash
# Instalador Seguro Magisk-Preserving para Kernel Custom SM-T733 Yupik Pro v3.5
# - Valida vermagic exacto sin '+' (5.4.254-qgki-28692233-abT733XXS9DYF1).
# - Inyecta Image en boot (conservando Magisk 30.7) y conserva el DTB stock GMU-fused en vendor_boot.

set -euo pipefail
SERIAL="${1:-$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')}"
if [ -z "$SERIAL" ]; then
  echo "Uso: $0 [ADB_SERIAL] [ART_DIR]"
  echo "Error: No se detectó ningún dispositivo ADB conectado."
  exit 1
fi
ART_DIR="${2:-$(cd "$(dirname "$0")" && pwd)/dist_v35}"
ADB="adb -s $SERIAL"

for req in Image utsrelease.txt; do
  if [ ! -f "$ART_DIR/$req" ]; then
    echo "Error: Falta $req en $ART_DIR"
    exit 1
  fi
done

if ! grep -qx '#define UTS_RELEASE "5.4.254-qgki-28692233-abT733XXS9DYF1"' "$ART_DIR/utsrelease.txt"; then
  echo "Error CRÍTICO: utsrelease.txt no coincide 1:1 con el vermagic de los 55 módulos .ko:"
  cat "$ART_DIR/utsrelease.txt"
  exit 1
fi

echo "=== Subiendo Image Yupik Pro v3.5 (vermagic verificado) ==="
$ADB push "$ART_DIR/Image" /data/local/tmp/s7fe_k35_Image

SU_BIN=$($ADB shell 'if [ -x /debug_ramdisk/su ]; then echo /debug_ramdisk/su; else command -v su; fi' | tr -d '\r')

$ADB shell "$SU_BIN" <<'ROOTEOF'
set -e
WORK=/data/local/tmp/s7fe_k35_work
mkdir -p "$WORK/boot"
MBOOT=/data/adb/magisk/magiskboot

echo "=== 1. Empaquetando nuevo boot.img conservando ramdisk Magisk 30.7 ==="
cd "$WORK/boot"
dd if=/dev/block/by-name/boot of=cur_boot.img bs=1048576
$MBOOT unpack cur_boot.img
cp /data/local/tmp/s7fe_k35_Image kernel
$MBOOT repack cur_boot.img new_boot.img

BOOT_SZ=$(wc -c < "$WORK/boot/new_boot.img")
[ "$BOOT_SZ" -gt 10000000 ] && [ "$BOOT_SZ" -le 100663296 ] || { echo "Error: new_boot.img inválido ($BOOT_SZ bytes)"; exit 1; }
dd if="$WORK/boot/new_boot.img" of=/dev/block/by-name/boot bs=1048576 conv=fsync

SVC=/data/adb/modules/z_s7fe_pro_optimizer/service.sh
if [ -f "$SVC" ]; then
  sed -i 's/echo westwood >/echo bbr >/g' "$SVC"
  sh -n "$SVC"
fi

echo 0 > /data/adb/s7fe_boot_count
sync
echo "=== YUPIK PRO v3.5 INSTALADO CON ÉXITO (DTB GMU STOCK INTACTO) ==="
ROOTEOF
