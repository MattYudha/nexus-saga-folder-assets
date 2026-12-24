"""
nxl_render_lib.py — bagian bersama renderer portrait Blender untuk Nexus Saga.

Dipakai DUA skrip:
  tools/render_hero_portraits.py   -> ls-portraits/<slug-hero>.png
  tools/render_item_portraits.py   -> ls-items/<stem>.png (gear & kosmetik)

Kenapa dipisah: keduanya butuh scene yang sama persis (SUN light, view transform
Standard, kamera 85 mm, framing dari extents nyata, tekstur dari .mtl sister).
Salinan yang bercabang akan selisih diam-diam — mis. satu skrip pakai AREA light
dan hasilnya hitam di skala CM.

Blender 5.3.1: `blender -b -P tools/<skrip>.py -- --catalog ... --out ...`
"""
import math
import os
import sys

import bpy
from mathutils import Vector


def log(m):
    sys.stdout.write("[render] %s\n" % m)
    sys.stdout.flush()


# --------------------------------------------------------------------- scene
def clear_scene():
    """Hapus semua objek KECUALI kamera.

    Pakai bpy.data.objects.remove langsung, bukan bpy.ops.object.delete:
    operator itu mengambil seluruh seleksi (termasuk kamera) dan sesudah itu
    scene.camera menunjuk StructRNA yang sudah di-remove -> render gagal
    dengan "ReferenceError: StructRNA of type Object has been removed".
    """
    for o in list(bpy.data.objects):
        if o.name.startswith("nxl_cam"):
            continue
        bpy.data.objects.remove(o, do_unlink=True)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.images,
                  bpy.data.armatures, bpy.data.actions):
        for item in list(block):
            try:
                block.remove(item)
            except Exception:
                pass


def world_bounds(objs):
    lo = Vector((1e18, 1e18, 1e18))
    hi = Vector((-1e18, -1e18, -1e18))
    for o in objs:
        if o.type != "MESH":
            continue
        for corner in o.bound_box:
            w = o.matrix_world @ Vector(corner)
            lo.x = min(lo.x, w.x)
            lo.y = min(lo.y, w.y)
            lo.z = min(lo.z, w.z)
            hi.x = max(hi.x, w.x)
            hi.y = max(hi.y, w.y)
            hi.z = max(hi.z, w.z)
    if lo.x > hi.x:
        return None
    return lo, hi


def aim(cam, target):
    d = target - cam.location
    if d.length == 0.0:
        return
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


# LIGHT_GAIN menaikkan seluruh energi SUN. Fase 4c poin 3 melaporkan portrait
# hero "agak redup", jadi gain > 1 boleh; defaults = hasil verifikasi visual
# (Iron Knight / Captain Hook / Fire Mage).
def build_lights(centre, span, gain=1.0):
    """Tiga SUN light: key dari depan-atas-kiri, fill dari depan-kanan, rim dari belakang.

    Sengaja SUN, bukan AREA: scene korpus berskala CM (tinggi ~135), jadi
    irradiance AREA runtuh sebagai 1/d² — 900 W pada jarak ~170 unit hasilnya
    hampir hitam. Sun bersifat direksional (W/m²) jadi tidak bergantung jarak.
    """
    s = max(span, 0.001)
    for name, direction, energy, angle in (
        # direction = vektor DARI sumber KE pusat ( Blender menyorot sepanjang -Z ).
        ("key", Vector((-0.55, -0.9, 0.75)), 3.6 * gain, math.radians(18.0)),
        ("fill", Vector((0.75, -0.65, -0.15)), 1.25 * gain, math.radians(35.0)),
        ("rim", Vector((0.25, 0.9, 0.55)), 1.9 * gain, math.radians(10.0)),
    ):
        ld = bpy.data.lights.new("nxl_" + name, type="SUN")
        ld.energy = energy
        ld.angle = angle
        lo = bpy.data.objects.new("nxl_" + name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = centre + direction.normalized() * (s * 3.0)
        aim(lo, centre)


def setup_scene(size, samples=24, engine="CYCLES"):
    scene = bpy.context.scene
    scene.render.engine = engine
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    if hasattr(scene, "cycles"):
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        try:
            scene.cycles.device = "CPU"
        except Exception:
            pass
    # 'Standard' bukan AgX/Filmic: AgX menumpulkan warna tekstur korpus yang
    # memang sudah datar (UV sheet abu-abu), dan portrait kartu tidak perlu filmic.
    try:
        scene.view_settings.view_transform = "Standard"
    except Exception:
        pass
    return scene


def new_camera():
    cam_d = bpy.data.cameras.new("nxl_cam")
    cam_d.lens = 85.0                       # telefoto: minim distorsi, portrait-like
    cam = bpy.data.objects.new("nxl_cam", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam
    return cam


def frame_cam(cam, centre, height, width, yaw_deg):
    """Kamera TEGAP DI DEPAN; jarak dari extents nyata supaya tidak terpotong.

    glTF Y-up sudah dikonversi Blender ke Z-up, jadi tinggi = sumbu Z dan lebar
    bidang pandang = sumbu X. Margin 1.14 = ruang bernapas di kartu.

    BATAS: memakai sumbu dunia, jadi objek yang sumbu panjangnya menunjuk ke
    arah kamera akan terforeshorten (OBSERVED: knight_sword.glb ekspor dengan
    sumbu panjang di glTF Z -> Blender Y = arah pandang, hasil render
    tampak seperti tinju dari ujung). Untuk item gunakan frame_cam_fit().
    """
    half = math.atan(18.0 / 85.0)           # sensor 36 mm, lens 85 mm
    dist = max((height * 0.5) / math.tan(half),
               (width * 0.5) / math.tan(half)) * 1.14
    a = math.radians(yaw_deg)
    cam.location = Vector((centre.x + math.sin(a) * dist,
                           centre.y - math.cos(a) * dist,
                           centre.z))
    aim(cam, centre)
    cam.data.clip_start = max(0.01, dist * 0.005)
    cam.data.clip_end = dist * 6.0 + 5000.0


def frame_cam_fit(cam, lo, hi, yaw_deg, margin=1.14):
    """Framing dari PROYEKSI bounding box ke bidang kamera — orientation-safe.

    Berbeda dengan frame_cam() yang mengira tinggi=sumbu Z / lebar=sumbu X,
    fungsi ini memproyeksikan kedelapan sudut bbox ke sumbu kanan/atas kamera
    lalu mencari jarak minimum supaya SEMUA sudut masuk bingkai. Itu yang
    membuat pedang yang sumbu panjangnya menunjuk ke depan tetap ter-frame
    penuh, dan kosmetik raksasa (angkorwat03_lface, 719x1133x639 cm) tidak
    terpotong.

   centre = (lo + hi) * 0.5. Margin sama dengan frame_cam (ruang bernapas).
    """
    half = math.atan(18.0 / 85.0)           # sensor 36 mm, lens 85 mm
    tan_h = math.tan(half)
    centre = (lo + hi) * 0.5
    a = math.radians(yaw_deg)
    # f = vektor dari centre KE kamera; right/up = basis kamera (up = +Z dunia).
    f = Vector((math.sin(a), -math.cos(a), 0.0))
    right = Vector((math.cos(a), math.sin(a), 0.0))
    up = Vector((0.0, 0.0, 1.0))
    need = 0.0
    for i in range(8):
        p = Vector((hi.x if i & 1 else lo.x,
                    hi.y if i & 2 else lo.y,
                    hi.z if i & 4 else lo.z))
        rel = p - centre
        t = rel.dot(f)                       # komponen searah kamera
        r = abs(rel.dot(right))
        u = abs(rel.dot(up))
        # depth = d - t  =>  d >= t + r/tanH  dan  d >= t + u/tanH
        need = max(need, t + r / tan_h, t + u / tan_h)
    dist = max(need, 0.001) * margin
    cam.location = centre + f * dist
    aim(cam, centre)
    # KLIP: default Blender clip_end = 1000. Scene korpus berskala CM dan item
    # terbesar (angkorwat03_lm, 972x882x1592 cm) butuh kamera ~4800 unit jauh —
    # tanpa ini SEMUA verteks ada di balik clip_end dan hasil render KOSONG
    # (OBSERVED: angkorwat03_lm.png putih polos sebelum perbaikan ini).
    cam.data.clip_start = max(0.01, dist * 0.005)
    cam.data.clip_end = dist * 6.0 + 5000.0
    return dist


# ------------------------------------------------------------------- glTF
def import_glb(glb):
    """Impor satu .glb; -> list objek MESH hasil impor.

    glTF ekspor korpus tidak membawa image (images: 0), jadi material dipasang
    ulang oleh pemanggil lewat make_material/find_texture.

    Sengaja memakai SELEKSI importer, bukan diff bpy.data.objects: glb korpus
    punya skeleton (skins + 19 tulang Bip01), dan importer Blender ikut
    meninggalkan objek yatim (OBSERVED: "Icosphere" 42 vertex di origin) serta
    ARMATURE. Diff akan ikut menghitung keduanya sebagai "bagian" — tidak
    terlihat di render (yatim / di dalam badan) tapi membuat jumlah mesh dan
    log menyesatkan. Importer menyeleksi mesh yang ia tampilkan, jadi itu
    sumber yang benar; fallback ke diff hanya bila seleksi kosong.
    """
    before = set(o.name for o in bpy.data.objects)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.import_scene.gltf(filepath=glb)
    bpy.context.view_layer.update()
    sel = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    if sel:
        return sel
    return [o for o in bpy.data.objects if o.name not in before and o.type == "MESH"]


# ----------------------------------------------------------------- tekstur
class TexFinder(object):
    """Path tekstur untuk <stem>.

    glTF korpus TIDAK punya image — warnanya ada di sibling .mtl (`map_Kd <x>.dds`).
    Urutan: (1) nama dari .mtl sibling (paling benar), (2) <stem>.dds/.png di
    folder tekstur korpus, (3) PNG hasil konversi Fase 3, (4) None.
    """

    def __init__(self, research, cache_png):
        self.mtl_dir = os.path.join(research, "parsed", "3d", "export")
        self.tex_dirs = (
            os.path.join(research, "extracted", "map", "resource", "texture"),
            os.path.join(research, "extracted", "rs", "resource", "texture"),
        )
        self.cache_png = cache_png

    def find(self, stem):
        mtl = os.path.join(self.mtl_dir, stem + ".mtl")
        if os.path.isfile(mtl):
            try:
                with open(mtl, encoding="utf-8", errors="replace") as fh:
                    for line in fh:
                        if line.lower().startswith("map_kd"):
                            parts = line.split(None, 1)
                            if len(parts) > 1:
                                t = os.path.basename(parts[1].strip().replace("\\", "/"))
                                for d in self.tex_dirs:
                                    p = os.path.join(d, t)
                                    if os.path.isfile(p):
                                        return p
            except OSError:
                pass
        for ext in (".dds", ".png"):
            for d in self.tex_dirs:
                p = os.path.join(d, stem + ext)
                if os.path.isfile(p):
                    return p
        p = os.path.join(self.cache_png, stem + ".png")
        return p if os.path.isfile(p) else None


def make_material(stem, tex_path):
    """Principled BSDF + Base Color dari tekstur. Roughness tinggi supaya tidak
    plastis — ini portrait kartu, bukan beauty render."""
    mat = bpy.data.materials.new("nxl_portrait_" + stem)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = None
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
            break
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.78
    if tex_path:
        img = bpy.data.images.load(tex_path, check_existing=True)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def assign(objs, mat):
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(mat)


def slug(name):
    """HARUS identik dengan NxAssetLoader.Slug() (C#) dan hero_slug() lama:
    ganti non-alk-numerik -> '-', rankat '--' -> '-', trim '-', lowercase."""
    s = "".join(c if (c.isalnum() or c in "-_") else "-" for c in (name or "").strip())
    while "--" in s:
        s = s.replace("--", "-")
    return (s.strip("-").lower()) or "x"