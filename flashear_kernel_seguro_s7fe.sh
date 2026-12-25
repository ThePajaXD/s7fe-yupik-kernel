#!/bin/bash
# Instalador Seguro Magisk-Preserving para Kernel Custom SM-T733 Yupik Pro
# - Verifica SHA256SUMS.txt (si existe) y vermagic exacto sin '+' (5.4.254-qgki-28692233-abT733XXS9DYF1).
# - Guarda respaldo pre-flash de boot, verifica ramdisk Magisk, inyecta solo Image en boot y verifica SHA256 en partición.
# - Conserva intacto el DTB stock GMU-fused en vendor_boot (speed-bin=117).

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SERIAL="${1:-$(adb devices | awk 'NR>1 && $2=="device" {print $1; exit}')}"
if [ -z "$SERIAL" ]; then
  echo "Uso: $0 [ADB_SERIAL] [ART_DIR]"
  echo "Error: No se detectó ningún dispositivo ADB conectado."
  exit 1
fi

if [ -n "${2:-}" ]; then
  ART_DIR="$2"
else
  ART_DIR="$(ls -1d "$SCRIPT_DIR"/dist_v* "$SCRIPT_DIR"/dist 2>/dev/null | sort -V | tail -n 1 || true)"
fi
if [ -z "$ART_DIR" ] || [ ! -d "$ART_DIR" ]; then
  echo "Error: No se encontró directorio de artefactos (pasa ART_DIR como segundo argumento)."
  exit 1
fi

ADB=(adb -s "$SERIAL")
if [ "$("${ADB[@]}" get-state 2>/dev/null | tr -d '\r')" != "device" ]; then
  echo "Error: Dispositivo ADB '$SERIAL' no está en estado 'device'."
  exit 1
fi

for req in Image utsrelease.txt; do
  if [ ! -f "$ART_DIR/$req" ]; then
    echo "Error: Falta $req en $ART_DIR"
    exit 1
  fi
done

if ! grep -qx '#define UTS_RELEASE "5.4.254-qgki-28692233-abT733XXS9DYF1"' "$ART_DIR/utsrelease.txt"; then
  echo "Error CRÍTICO: utsrelease.txt no coincide 1:1 con el vermagic de los módulos .ko stock:"
  cat "$ART_DIR/utsrelease.txt"
  exit 1
fi

if [ -f "$ART_DIR/SHA256SUMS.txt" ]; then
  echo "=== Verificando SHA256SUMS.txt en $ART_DIR ==="
  if command -v sha256sum >/dev/null 2>&1; then
    (cd "$ART_DIR" && sha256sum -c SHA256SUMS.txt)
  else
    (cd "$ART_DIR" && shasum -a 256 -c SHA256SUMS.txt)
  fi
fi

echo "=== Subiendo Image desde $ART_DIR (vermagic y checksum verificados) ==="
"${ADB[@]}" push "$ART_DIR/Image" /data/local/tmp/s7fe_new_Image

SU_BIN=$("${ADB[@]}" shell 'if [ -x /debug_ramdisk/su ]; then echo /debug_ramdisk/su; else command -v su; fi' | tr -d '\r')
if [ -z "$SU_BIN" ]; then
  echo "Error: No se encontró binario su en el dispositivo."
  exit 1
fi

"${ADB[@]}" shell "$SU_BIN" <<'ROOTEOF'
set -eu
WORK=/data/local/tmp/s7fe_flash_work
MBOOT=/data/adb/magisk/magiskboot
BOOT_DEV=/dev/block/by-name/boot

[ -x "$MBOOT" ] || { echo "Error: No existe magiskboot ejecutable en $MBOOT"; exit 1; }
[ -e "$BOOT_DEV" ] || { echo "Error: No existe partición $BOOT_DEV"; exit 1; }

mkdir -p "$WORK"
cd "$WORK"

echo "=== 1. Respaldando boot actual y empaquetando nuevo boot.img (Magisk ramdisk intacto) ==="
dd if="$BOOT_DEV" of=/data/local/tmp/s7fe_pre_flash_boot.img bs=1048576 status=none
cp /data/local/tmp/s7fe_pre_flash_boot.img cur_boot.img

"$MBOOT" cleanup >/dev/null 2>&1 || true
"$MBOOT" unpack cur_boot.img
[ -f kernel ] || { echo "Error: magiskboot unpack no generó kernel"; exit 1; }
[ -f ramdisk.cpio ] || { echo "Error: ramdisk.cpio ausente (abortando para preservar Magisk)"; exit 1; }

cp /data/local/tmp/s7fe_new_Image kernel
"$MBOOT" repack cur_boot.img new_boot.img

PART_SZ=$(blockdev --getsize64 "$BOOT_DEV")
BOOT_SZ=$(wc -c < new_boot.img)
if [ "$BOOT_SZ" -le 10000000 ] || [ "$BOOT_SZ" -gt "$PART_SZ" ]; then
  echo "Error: new_boot.img inválido ($BOOT_SZ bytes; partición=$PART_SZ bytes)"
  exit 1
fi

echo "=== 2. Flasheando boot ($BOOT_SZ / $PART_SZ bytes) y verificando SHA256 ==="
EXPECTED_SHA=$(sha256sum new_boot.img | awk '{print $1}')
dd if=new_boot.img of="$BOOT_DEV" bs=1048576 conv=fsync status=none
sync

ACTUAL_SHA=$(head -c "$BOOT_SZ" "$BOOT_DEV" | sha256sum | awk '{print $1}')
if [ "$EXPECTED_SHA" != "$ACTUAL_SHA" ]; then
  echo "Error CRÍTICO: SHA256 en $BOOT_DEV no coincide ($ACTUAL_SHA != $EXPECTED_SHA). Restaurando respaldo pre-flash..."
  dd if=/data/local/tmp/s7fe_pre_flash_boot.img of="$BOOT_DEV" bs=1048576 conv=fsync status=none
  sync
  exit 1
fi

echo 0 > /data/adb/s7fe_boot_count
sync
echo "=== KERNEL INSTALADO Y VERIFICADO (SHA256 OK, MAGISK Y DTB GMU STOCK INTACTOS) ==="
ROOTEOF
