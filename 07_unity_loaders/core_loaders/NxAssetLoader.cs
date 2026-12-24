using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

namespace Nexus
{
    /// <summary>
    /// Fase 3 (a684 &sect;3): runtime loader untuk aset korpus REA.
    ///
    /// ANTI-FREEZE. Korpus REA = 86.243 file / ~3,7 GiB di
    /// <c>LS_RESEARCH_PATH</c> (default <c>C:\Users\US3R\rea-work</c>). JANGAN
    /// disalin ke <c>Assets/</c>. Yang Boleh ada di dalam <c>Assets/</c> hanya
    /// hasil turunan yang ber-budget:
    ///
    ///   game/Assets/NexusCache/ls-assets/*.png   &lt;- tools/convert_dds_to_png.py
    ///
    /// Jadi kelas ini melakukan tiga hal saja:
    ///   1. me-resolve path absolut dari <see cref="ResearchRoot"/>,
    ///   2 membaca byte dengan LRU cache ber-budget byte (32-bit ~2 GB),
    ///   3. mengembalikan <see cref="Texture2D"/> untuk PNG yang sudah ada.
    ///
    /// BATASAN YANG JUJUR (jangan dianggap selesai):
    ///   * GLB hasil <c>export_mesh.py</c> hanya GEOMETRI. Teramati:
    ///     <c>images: null</c>, <c>samplers: null</c>, tanpa <c>skins</c> dan
    ///     tanpa <c>animations</c>. Jadi rig + animasi + tekstur TIDAK ikut di
    ///     dalam GLB; harus dirangkai di sini dari <c>.skl</c> + <c>.ani</c> +
    ///     <c>.dds</c>. Itu pekerjaan Fase 3 berikutnya, belum dikerjakan.
    ///   * Material LS menyebut tekstur lewat baris <c>texture X.dds</c> di
    ///     dalam blok <c>texture_unit</c> (OBSERVED di knight_body.txt), bukan
    ///     lewat field GLB.
    ///   * Di dalam build (bukan editor), file di <c>Assets/NexusCache/</c>
    ///     ikut ter-bake; di editor perlu <c>AssetDatabase.Refresh()</c> dulu
    ///     supaya PNG hasil konversi ter-import.
    /// </summary>
    public static class NxAssetLoader
    {
        // ------------------------------------------------------------- konstanta

        /// <summary>a684 &sect;3: sentimeter -&gt; unit Unity/Quantum.</summary>
        public const float CmToUnit = 0.01f;

        /// <summary>Tick 60 Hz; rumus ticks = round(fullTime_ms * 60 / 1000).</summary>
        public const int TickHz = 60;

        /// <summary>
        /// Budget byte untuk LRU. 192 MB aman di address space 2 GB proses 32-bit;
        /// korpus penuh (1,5 GiB) pasti tidak muat.
        /// </summary>
        public const int BudgetBytes = 192 * 1024 * 1024;

        /// <summary>Folder cache di dalam Assets/ (di-gitignore, bukan sumber).</summary>
        public const string CacheRelPath = "Assets/NexusCache/ls-assets";

        private const string DefaultResearchRoot = @"C:\Users\US3R\rea-work";

        // ----------------------------------------------------------------- state

        private static string _researchRoot;
        private static bool _rootResolved;
        private static readonly LinkedList<string> _lru = new LinkedList<string>();
        private static readonly Dictionary<string, LinkedListNode<string>> _lruIndex =
            new Dictionary<string, LinkedListNode<string>>(StringComparer.Ordinal);
        private static readonly Dictionary<string, byte[]> _bytes =
            new Dictionary<string, byte[]>(StringComparer.Ordinal);
        private static long _cachedBytes;

        // -------------------------------------------------------------- resolver

        /// <summary>Akar korpus: env <c>LS_RESEARCH_PATH</c>, kalau tidak jalur default.</summary>
        public static string ResearchRoot
        {
            get
            {
                if (_rootResolved) return _researchRoot;
                _rootResolved = true;
                var env = Environment.GetEnvironmentVariable("LS_RESEARCH_PATH");
                var cand = !string.IsNullOrEmpty(env) ? env : DefaultResearchRoot;
                _researchRoot = Directory.Exists(cand) ? Path.GetFullPath(cand) : null;
                return _researchRoot;
            }
        }

        /// <summary>true bila korpus REA benar-benar ada di disk.</summary>
        public static bool Available
        {
            get { return ResearchRoot != null; }
        }

        /// <summary>Folder cache PNG di dalam project Unity.</summary>
        public static string CacheRoot
        {
            get
            {
                var p = Path.Combine(UnityEngine.Application.dataPath, "..", CacheRelPath.Replace('/', Path.DirectorySeparatorChar));
                return Path.GetFullPath(p);
            }
        }

        /// <summary>Path absolut <c>parsed/3d/export/&lt;stem&gt;.glb</c>, atau null.</summary>
        public static string GlbFor(string meshStem)
        {
            var root = ResearchRoot;
            if (root == null || string.IsNullOrEmpty(meshStem)) return null;
            var p = Path.Combine(root, "parsed", "3d", "export", meshStem + ".glb");
            return File.Exists(p) ? p : null;
        }

        /// <summary>Path absolut <c>parsed/catalog/catalog_ls_*.json</c>, atau null.</summary>
        public static string CatalogJson(string name)
        {
            var root = ResearchRoot;
            if (root == null || string.IsNullOrEmpty(name)) return null;
            var p = Path.Combine(root, "parsed", "catalog", name);
            return File.Exists(p) ? p : null;
        }

        /// <summary>Path absolut PNG cache untuk satu stem tekstur, atau null.</summary>
        public static string PngFor(string textureStem)
        {
            if (string.IsNullOrEmpty(textureStem)) return null;
            var p = Path.Combine(CacheRoot, textureStem + ".png");
            return File.Exists(p) ? p : null;
        }

        // ------------------------------------------------------------- byte cache

        /// <summary>
        /// Baca satu file dengan LRU ber-budget byte. Path di luar korpus tetap
        /// boleh (dipakai untuk <c>.asset</c>), jadi tidak dibatasi ke ResearchRoot.
        /// </summary>
        public static byte[] Read(string absPath)
        {
            if (string.IsNullOrEmpty(absPath)) return null;
            byte[] got;
            if (_bytes.TryGetValue(absPath, out got))
            {
                Touch(absPath);
                return got;
            }
            if (!File.Exists(absPath)) return null;

            var data = File.ReadAllBytes(absPath);
            _bytes[absPath] = data;
            _lruIndex[absPath] = _lru.AddFirst(absPath);
            _cachedBytes += data.Length;

            while (_cachedBytes > BudgetBytes && _lru.Last != null)
            {
                var victim = _lru.Last.Value;
                _lru.RemoveLast();
                _lruIndex.Remove(victim);
                byte[] v;
                if (_bytes.TryGetValue(victim, out v))
                {
                    _bytes.Remove(victim);
                    _cachedBytes -= v.Length;
                }
            }
            return data;
        }

        private static void Touch(string absPath)
        {
            LinkedListNode<string> n;
            if (_lruIndex.TryGetValue(absPath, out n) && n != _lru.First)
            {
                _lru.Remove(n);
                _lruIndex[absPath] = _lru.AddFirst(absPath);
            }
        }

        /// <summary>Total byte yang sedang di-cache (untuk debug / anti-freeze).</summary>
        public static long CachedBytes { get { return _cachedBytes; } }

        /// <summary>Kosongkan cache. Dipanggil saat korpus berpindah atau saat teardown.</summary>
        public static void ClearCache()
        {
            _bytes.Clear();
            _lru.Clear();
            _lruIndex.Clear();
            _cachedBytes = 0;
        }

        // --------------------------------------------------------------- tekstur

        private static Texture2D LoadTex(string absPng, string relDir)
        {
            if (absPng == null) return null;
#if UNITY_EDITOR
            var rel = relDir + "/" + Path.GetFileName(absPng);
            var t = UnityEditor.AssetDatabase.LoadAssetAtPath<Texture2D>(rel);
            if (t == null)
            {
                UnityEditor.AssetDatabase.Refresh();
                t = UnityEditor.AssetDatabase.LoadAssetAtPath<Texture2D>(rel);
            }
            return t;
#else
            var bytes = Read(absPng);
            if (bytes == null) return null;
            var t2 = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            t2.hideFlags = HideFlags.DontSave;
            if (!t2.LoadImage(bytes)) { UnityEngine.Object.Destroy(t2); return null; }
            return t2;
#endif
        }

        /// <summary>
        /// <see cref="Texture2D"/> untuk stem tekstur. Hanya berhasil bila PNG
        /// hasil <c>convert_dds_to_png.py</c> sudah ada di cache.
        /// </summary>
        public static Texture2D Texture(string textureStem)
        {
            return LoadTex(PngFor(textureStem), CacheRelPath);
        }

        /// <summary>Folder portrait 256×256 hasil render Blender (di dalam project).</summary>
        public const string PortraitRelPath = "Assets/NexusCache/ls-portraits";

        public static string PortraitRoot
        {
            get
            {
                var p = Path.Combine(UnityEngine.Application.dataPath, "..",
                    PortraitRelPath.Replace('/', Path.DirectorySeparatorChar));
                return Path.GetFullPath(p);
            }
        }

        /// <summary>
        /// Slug kartu dari nama hero. HARUS identik dengan <c>hero_slug()</c> di
        /// tools/render_hero_portraits.py — kalau berbeda, portrait tidak ketemu
        /// dan kartu kembali ke lembaran tekstur UV.
        /// </summary>
        public static string Slug(string name)
        {
            if (string.IsNullOrEmpty(name)) return "";
            var sb = new System.Text.StringBuilder(name.Length);
            foreach (var ch in name)
                sb.Append(char.IsLetterOrDigit(ch) || ch == '-' || ch == '_' ? ch : '-');
            var s = sb.ToString();
            while (s.Contains("--")) s = s.Replace("--", "-");
            return s.Trim('-').ToLowerInvariant();
        }

        /// <summary>
        /// Portrait 3D asli (render Blender, tampak depan, background transparan).
        /// null bila hero-nya belum dirender (4 hero tanpa .glb) atau Blender
        /// belum dijalankan — pemanggil falling back ke <see cref="Texture"/>.
        /// </summary>
        public static Texture2D Portrait(string slug)
        {
            if (string.IsNullOrEmpty(slug)) return null;
            var p = Path.Combine(PortraitRoot, slug + ".png");
            return File.Exists(p) ? LoadTex(p, PortraitRelPath) : null;
        }

        /// <summary>
        /// Folder thumbnail GEAR &amp; KOSMETIK 256×256 hasil render Blender
        /// (tools/render_item_portraits.py). Berbeda dari <see cref="PortraitRelPath"/>
        /// yang khusus hero: kartu gear/kosmetik menampilkan SATU item ter-framing
        /// sendiri, bukan rangkaian ruang tubuh.
        /// </summary>
        public const string ItemRelPath = "Assets/NexusCache/ls-items";

        public static string ItemRoot
        {
            get
            {
                var p = Path.Combine(UnityEngine.Application.dataPath, "..",
                    ItemRelPath.Replace('/', Path.DirectorySeparatorChar));
                return Path.GetFullPath(p);
            }
        }

        /// <summary>
        /// Thumbnail 3D gear/kosmetik. KUNCINYA stem <c>mesh</c> dari catalog
        /// (NxAssetLoader.Slug sudah diterapkan di pemanggil) — stem .glb sumber
        /// boleh berbeda (OBSERVED: Knight Longsword memakai .glb knight_sword
        /// sedangkan stem mesh-nya "knight_ironsword"), jadi pemanggil HARUS
        /// memakai <c>g.mesh</c>/<c>cd.mesh</c>, bukan stem .glb.
        /// null bila belum dirender — pemanggil falling back ke <see cref="Texture"/>.
        /// </summary>
        public static Texture2D ItemPortrait(string stem)
        {
            if (string.IsNullOrEmpty(stem)) return null;
            var p = Path.Combine(ItemRoot, Slug(stem) + ".png");
            return File.Exists(p) ? LoadTex(p, ItemRelPath) : null;
        }

        // -------------------------------------------------- .skl / .ani (slot Fase 5)

        // Folder korpus tempat skeleton/animasi hidup. Terverifikasi 2026-12-22
        // (486 .skl, 17.337 .ani) — BUKAN satu folder saja, jadi beberapa kandidat.
        private static readonly string[] SklDirs =
        {
            "extracted/map/resource/skeleton",
            "extracted/rs/resource/skeleton",
        };
        private static readonly string[] AniDirs =
        {
            "extracted/map/resource/animation",
            "extracted/rs/resource/animation",
        };

        private static string Probe(string[] dirs, string name, string ext)
        {
            var root = ResearchRoot;
            if (root == null || string.IsNullOrEmpty(name)) return null;
            for (int i = 0; i < dirs.Length; i++)
            {
                var d = Path.Combine(root, dirs[i].Replace('/', Path.DirectorySeparatorChar));
                var f = Path.Combine(d, name + ext);
                if (File.Exists(f)) return f;
            }
            return null;
        }

        /// <summary>
        /// Path absolut <c>&lt;name&gt;.skl</c>, atau null. Best-effort: hanya
        /// folder di atas yang diprobe, bukan indeks seluruh korpus.
        /// </summary>
        public static string SklFor(string name) { return Probe(SklDirs, name, ".skl"); }

        /// <summary>Path absolut <c>&lt;name&gt;.ani</c>, atau null (lihat <see cref="SklFor"/>).</summary>
        public static string AniFor(string name) { return Probe(AniDirs, name, ".ani"); }

        // -------------------------------------------------------------- collider

        // CATATAN accessibility: ketiga DTO di bawah WAJIB public. Kelas induk
        // (NxAssetLoader) public dan `Colliders` public, jadi property type-nya
        // tidak boleh lebih private -- kalau private muncul CS0053
        // "Inconsistent accessibility" dan Assembly-CSharp gagal dikompilasi.
        [Serializable]
        public class PrimDto
        {
            public float[] centerCm;
            public float[] sizeCm;
            public float[] centerUnit;
            public float[] sizeUnit;
            public float[][] axes;
            public float[][] cornersUnit;
            public bool orthonormal;
        }

        [Serializable]
        public class ColliderDto
        {
            public string assetKey;
            public string sourceRel;
            public string kind;
            public bool eofExact;
            public int nPrimitives;
            public int nVertices;
            public int nFaces;
            public string boneName;
            public PrimDto[] primitives;
        }

        [Serializable]
        public class ColliderDoc
        {
            public string schema;
            public int count;
            public int unparsed;
            public ColliderDto[] colliders;
        }

        private static ColliderDoc _colliders;

        /// <summary>
        /// <c>catalog_ls_colliders.json</c> (557 entri, OBB &times; 0.01). Null bila
        /// korpus tidak ada atau JSON tidak bisa dibaca.
        /// </summary>
        public static ColliderDoc Colliders
        {
            get
            {
                if (_colliders != null) return _colliders;
                var p = CatalogJson("catalog_ls_colliders.json");
                if (p == null) return null;
                try
                {
                    _colliders = JsonUtility.FromJson<ColliderDoc>(File.ReadAllText(p));
                }
                catch (Exception ex)
                {
                    Debug.LogWarning("[NxAssetLoader] collider catalog gagal: " + ex.Message);
                    return null;
                }
                return _colliders;
            }
        }

        /// <summary>
        /// 8 sudut OBB satu primitif dalam unit Nexus (sudah &times; <see cref="CmToUnit"/>).
        /// Null bila tidak ada.
        /// </summary>
        public static Vector3[] ObbCorners(string assetKey, int primIndex)
        {
            var doc = Colliders;
            if (doc == null || doc.colliders == null) return null;
            foreach (var c in doc.colliders)
            {
                if (c.assetKey != assetKey || c.primitives == null) continue;
                if (primIndex < 0 || primIndex >= c.primitives.Length) return null;
                var corners = c.primitives[primIndex].cornersUnit;
                if (corners == null || corners.Length < 8) return null;
                var outv = new Vector3[8];
                for (int i = 0; i < 8; i++)
                {
                    var row = corners[i];
                    if (row == null || row.Length < 3) return null;
                    outv[i] = new Vector3(row[0], row[1], row[2]);
                }
                return outv;
            }
            return null;
        }
    }
}