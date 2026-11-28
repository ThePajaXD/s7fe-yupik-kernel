#!/bin/bash
# Instalador Seguro Magisk-Preserving para Kernel Custom SM-T733 Yupik Pro v3.2
# - Valida vermagic exacto sin '+' (5.4.254-qgki-28692233-abT733XXS9DYF1) antes de tocar particiones.
# - Inyecta Image en boot (conservando ramdisk Magisk 30.7) y yupik.dtb en vendor_boot.
# - Respaldo verificado en ~/ai-ops/adb-reloj/backup_s7fe_20261120/ + TWRP en RECOVERY.

set -euo pipefail
SERIAL="${1:-YOUR_ADB_SERIAL}"
ART_DIR="${2:-$(cd "$(dirname "$0")" && pwd)/dist_v32}"
ADB="adb -s $SERIAL"

for req in Image yupik.dtb utsrelease.txt; do
  if [ ! -f "$ART_DIR/$req" ]; then
    echo "Error: Falta $req en $ART_DIR"
    exit 1
  fi
done

if ! grep -qx '#define UTS_RELEASE "5.4.254-qgki-28692233-abT733XXS9DYF1"' "$ART_DIR/utsrelease.txt"; then
  echo "Error CRÍTICO: utsrelease.txt no coincide 1:1 con el vermagic de los 54 módulos .ko:"
  cat "$ART_DIR/utsrelease.txt"
  exit 1
fi

echo "=== Subiendo Image y yupik.dtb (v3.2 vermagic verificado) ==="
$ADB push "$ART_DIR/Image" /data/local/tmp/s7fe_k32_Image
$ADB push "$ART_DIR/yupik.dtb" /data/local/tmp/s7fe_k32_yupik.dtb

SU_BIN=$($ADB shell 'if [ -x /debug_ramdisk/su ]; then echo /debug_ramdisk/su; else command -v su; fi' | tr -d '\r')

$ADB shell "$SU_BIN" <<'ROOTEOF'
set -e
WORK=/data/local/tmp/s7fe_k32_work
mkdir -p "$WORK/boot" "$WORK/vboot"
MBOOT=/data/adb/magisk/magiskboot

echo "=== 1. Empaquetando nuevo boot.img conservando ramdisk Magisk 30.7 ==="
cd "$WORK/boot"
dd if=/dev/block/by-name/boot of=cur_boot.img bs=1048576
$MBOOT unpack cur_boot.img
cp /data/local/tmp/s7fe_k32_Image kernel
$MBOOT repack cur_boot.img new_boot.img
ls -lh new_boot.img

echo "=== 2. Empaquetando nuevo vendor_boot.img con Adreno 642L 220-645MHz DTB ==="
cd "$WORK/vboot"
dd if=/dev/block/by-name/vendor_boot of=cur_vboot.img bs=1048576
rc=0
$MBOOT unpack -h cur_vboot.img || rc=$?
[ "$rc" -eq 0 ] || [ "$rc" -eq 3 ] || { echo "Error magiskboot unpack vendor_boot (rc=$rc)"; exit 1; }
[ -f dtb ] && [ -f header ] || { echo "Error: faltan dtb o header tras unpack"; exit 1; }
cp /data/local/tmp/s7fe_k32_yupik.dtb dtb
sed -i 's/msm_rtb.filter=0x237/msm_rtb.filter=0x0/g; s/printk.devkmsg=on/printk.devkmsg=off audit=0/g' header
$MBOOT repack cur_vboot.img new_vboot.img
ls -lh new_vboot.img

echo "=== 3. Validando tamaños antes de flashear ==="
BOOT_SZ=$(wc -c < "$WORK/boot/new_boot.img")
VBOOT_SZ=$(wc -c < "$WORK/vboot/new_vboot.img")
[ "$BOOT_SZ" -gt 10000000 ] && [ "$BOOT_SZ" -le 100663296 ] || { echo "Error: new_boot.img inválido ($BOOT_SZ bytes)"; exit 1; }
[ "$VBOOT_SZ" -gt 500000 ] && [ "$VBOOT_SZ" -le 69206016 ] || { echo "Error: new_vboot.img inválido ($VBOOT_SZ bytes)"; exit 1; }
echo "boot=$BOOT_SZ bytes | vendor_boot=$VBOOT_SZ bytes (OK)"

echo "=== 4. Flasheando particiones boot y vendor_boot verificadas ==="
dd if="$WORK/boot/new_boot.img" of=/dev/block/by-name/boot bs=1048576 conv=fsync
dd if="$WORK/vboot/new_vboot.img" of=/dev/block/by-name/vendor_boot bs=1048576 conv=fsync

# Actualizar z_s7fe_pro_optimizer para aprovechar TCP BBR, TEO cpuidle y GPU 220-645MHz con Escudo Térmico 62/68°C
SVC=/data/adb/modules/z_s7fe_pro_optimizer/service.sh
sed -i 's/echo westwood >/echo bbr >/g' "$SVC"
sed -i 's/echo 315000000 > \/sys\/class\/kgsl\/kgsl-3d0\/devfreq\/min_freq/echo 220000000 > \/sys\/class\/kgsl\/kgsl-3d0\/devfreq\/min_freq/g' "$SVC"
sed -i 's/echo 550000000 > \/sys\/class\/kgsl\/kgsl-3d0\/devfreq\/max_freq/echo 645000000 > \/sys\/class\/kgsl\/kgsl-3d0\/devfreq\/max_freq\n  echo teo > \/sys\/devices\/system\/cpu\/cpuidle\/current_governor 2>\/dev\/null/g' "$SVC"
sed -i 's/echo 2 > \/sys\/class\/kgsl\/kgsl-3d0\/thermal_pwrlevel/echo 4 > \/sys\/class\/kgsl\/kgsl-3d0\/thermal_pwrlevel/g' "$SVC"
sed -i 's/echo 1 > \/sys\/class\/kgsl\/kgsl-3d0\/thermal_pwrlevel/echo 2 > \/sys\/class\/kgsl\/kgsl-3d0\/thermal_pwrlevel/g' "$SVC"
sh -n "$SVC" || { echo "Error de sintaxis en $SVC"; exit 1; }

echo 0 > /data/adb/s7fe_boot_count
sync
echo "=== LISTO PARA REINICIAR CON KERNEL CUSTOM YUPIK PRO v3.2 ==="
ROOTEOF
