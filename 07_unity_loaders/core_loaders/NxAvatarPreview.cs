using UnityEngine;

namespace Nexus
{
    /// <summary>
    /// Fase 4: preview avatar 3D di panel "DIPAKAI" (layar Inventory).
    ///
    /// Pola sama dengan <c>NexusLobbyController.Vfx</c> yang sudah jalan di
    /// proyek ini: layer khusus + Camera sendiri yang me-render ke RenderTexture,
    /// lalu RT itu dipakai sebagai backgroundImage VisualElement lewat
    /// <c>Background.FromRenderTexture</c>. Camera utama lobby di-cull supaya
    /// tidak ikut melihat layer ini.
    ///
    /// Skala: vertex .glb dalam CM dikali <see cref="CmToUnit"/> (0.01) =
    /// konstanta kalibrasi docs/38. Pivot korpus = kaki di y=0 untuk mesh badan,
    /// sedangkan kosmetik di-author dalam ruang tubuh absolut → mesh HANYA
    /// dipusatkan di X/Z, Y dibiarkan (lihat komentar di <see cref="Show"/>).
    ///
    /// Slot Fase 5: <see cref="SkeletonPath"/> dan <see cref="AnimPaths"/>
    /// SUDAH tersedia (di-resolve lewat <c>NxAssetLoader.SklFor/AniFor</c>) tapi
    /// BELUM dipakai renderer — skinning &amp; klip animasi menyusul.
    /// </summary>
    public sealed class NxAvatarPreview : MonoBehaviour
    {
        /// <summary>cm → unit (docs/38). 135 cm → 1,35 unit.</summary>
        public const float CmToUnit = 0.01f;

        private const int RtW = 512, RtH = 512;
        private const string ShaderName = "Nexus/AvatarUnlit";
        /// <summary>Jauh dari VfxOrigin (0, 2000, 0) supaya tidak bertumpang tindih.</summary>
        private static readonly Vector3 PreviewOrigin = new Vector3(0f, -2000f, 0f);

        private RenderTexture _rt;
        private Camera _cam;
        private GameObject _holder;
        private MeshFilter _mf;
        private MeshRenderer _mr;
        private Mesh _mesh;
        private Material _mat;
        private int _layer = 30;
        private float _yaw;
        private bool _built;

        public RenderTexture Target { get { return _rt; } }
        public bool HasAvatar { get; private set; }

        /// <summary>
        /// True → auto-rotate + <c>Camera.Render()</c> tiap frame. Pemilik matikan
        /// saat halaman Inventory tidak terlihat supaya RT 512² tidak percuma.
        /// </summary>
        public bool Active { get; set; }
        public string MeshStem { get; private set; }
        public string TextureStem { get; private set; }
        /// <summary>Alasan gagal (null = sukses / belum diminta).</summary>
        public string LastError { get; private set; }

        /// <summary>Slot Fase 5: path <c>.skl</c> yang ter-resolve — belum dipakai renderer.</summary>
        public string SkeletonPath { get; private set; }
        /// <summary>Slot Fase 5: path <c>.ani</c> yang ter-resolve — belum dipakai renderer.</summary>
        public string[] AnimPaths { get; private set; }

        // ------------------------------------------------------------------ build

        /// <summary>Buat RT + camera + holder sekali. Aman dipanggil berulang.</summary>
        public void Ensure()
        {
            if (_built) return;
            _built = true;

            // Layer sama dengan VFX bila tag-nya ada; kalau tidak, cari layer kosong.
            _layer = LayerMask.NameToLayer("UIFX");
            if (_layer < 0) _layer = FindFreeLayer();

            _rt = new RenderTexture(RtW, RtH, 0, RenderTextureFormat.ARGB32) { name = "NxAvatarPreview_RT" };
            _rt.Create();

            _holder = new GameObject("NxAvatarPreview_Holder");
            _holder.layer = _layer;
            _holder.transform.position = PreviewOrigin;
            _mf = _holder.AddComponent<MeshFilter>();
            _mr = _holder.AddComponent<MeshRenderer>();
            _mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            _mr.receiveShadows = false;

            var camGO = new GameObject("NxAvatarPreview_Cam");
            camGO.layer = _layer;
            camGO.transform.position = PreviewOrigin + new Vector3(0f, 0f, -3f);
            _cam = camGO.AddComponent<Camera>();
            _cam.fieldOfView = 40f;
            _cam.clearFlags = CameraClearFlags.SolidColor;
            _cam.backgroundColor = new Color(0.055f, 0.065f, 0.085f, 1f);
            _cam.cullingMask = 1 << _layer;
            _cam.targetTexture = _rt;
            _cam.allowHDR = false;
            _cam.allowMSAA = false;
            _cam.depth = -21;
            _cam.nearClipPlane = 0.05f;
            _cam.farClipPlane = 40f;

            var mainCam = Camera.main;
            if (mainCam != null) mainCam.cullingMask &= ~(1 << _layer);

            var sh = Shader.Find(ShaderName) ?? Shader.Find("Unlit/Texture");
            _mat = sh != null ? new Material(sh) { name = "nxl_avatar" } : null;
            if (_mat != null) _mat.color = Color.white;
        }

        private static int FindFreeLayer()
        {
            for (int i = 30; i >= 8; i--)
                if (string.IsNullOrEmpty(LayerMask.LayerToName(i))) return i;
            return 30;
        }

        // ------------------------------------------------------------------ show

        /// <summary>
        /// Tampilkan satu mesh. <paramref name="textureStem"/> = stem PNG di
        /// NexusCache/ls-assets (boleh null → dicoba dari <c>map_Kd</c> .mtl).
        /// </summary>
        public void Show(string meshStem, string textureStem)
        {
            Ensure();
            MeshStem = meshStem;
            TextureStem = textureStem;
            LastError = null;
            HasAvatar = false;

            if (_mr != null) _mr.enabled = false;
            if (string.IsNullOrEmpty(meshStem)) return;

            string glb = NxAssetLoader.GlbFor(meshStem);
            if (glb == null) { LastError = "glb tidak ada: " + meshStem; return; }

            string err;
            NxGltfMesh.Result r = NxGltfMesh.Load(glb, CmToUnit, out err);
            if (r == null) { LastError = err; return; }

            // PUSATKAN X/Z SAJA — JANGAN sentuh Y.
            //
            // Ukuran korpus (7 .glb, accessor min/max glTF):
            //   knight_body        y 0 → 135,09   x ±63,90   z ±22,2   ← kaki di y=0
            //   costume_033_body   y −2,12 → 136  x ±58,78
            //   jinmori_body       y 3,42 → 135   x ±54
            //   bindhair_01        y 133,64 → 162,71         ← ruang tubuh, BUKAN pivot kaki
            //   2013santa_hat      y 152,59 → 176,92         ← ruang tubuh
            //   reaper_scythe_02   y 34,64 → 109,87  x −156 → −31      ← senjata, geser X
            // Jadi kosmetik di-author dalam ruang tubuh ABSOLUT (tanah tetap y=0),
            // bukan masing-masing punya pivot kaki. Kalau mesh di-sentralkan ke
            // centroid, rambut/topi tidak bisa ditumpuk di atas badan di Fase 5.
            // Auto-rotate tetap aman: memutar around sumbu Y holder, dan badan sudah
            // terpusat di x/z (pusat x knight_body = 0,00) sehingga tidak goyang.
            Vector3 c = r.Bounds.center;
            Vector3[] v = r.Vertices;
            for (int i = 0; i < v.Length; i++) { v[i].x -= c.x; v[i].z -= c.z; }
            r.Bounds = new Bounds(new Vector3(0f, c.y, 0f), r.Bounds.size);

            if (_mesh != null) Destroy(_mesh);
            _mesh = NxGltfMesh.BuildMesh(r, "nxl_avatar_" + meshStem);
            _mf.sharedMesh = _mesh;

            string texStem = !string.IsNullOrEmpty(textureStem) ? textureStem : r.TextureStem;
            Texture2D tex = !string.IsNullOrEmpty(texStem) ? NxAssetLoader.Texture(texStem) : null;
            if (_mat != null)
            {
                _mat.mainTexture = tex;
                _mat.color = tex != null ? Color.white : new Color(0.58f, 0.61f, 0.68f, 1f);
            }

            // Framing: kamera menatap TINGGI badan (bounds.center.y), bukan PreviewOrigin,
            // karena Y sengaja tidak disentralkan (lihat komentar pivot di atas).
            float rad = Mathf.Max(r.Bounds.size.magnitude * 0.5f, 0.05f);
            if (_cam != null)
            {
                Vector3 look = PreviewOrigin + new Vector3(0f, r.Bounds.center.y, 0f);
                _cam.transform.position = look + new Vector3(0f, 0f, -rad * 3.2f);
                _cam.transform.rotation = Quaternion.LookRotation(Vector3.forward);
                _cam.nearClipPlane = Mathf.Max(rad * 0.02f, 0.01f);
                _cam.farClipPlane = rad * 8f + 1f;
            }

            // Slot Fase 5 — resolved sekarang, dipakai renderer nanti.
            SkeletonPath = NxAssetLoader.SklFor(meshStem);

            if (_mr != null) _mr.enabled = true;
            HasAvatar = true;
            _yaw = 0f;
        }

        /// <summary>
        /// Isi slot <see cref="AnimPaths"/> dari nama basis klip .ani
        /// (tanpa ekstensi). Dipanggil oleh pemilik data (katalog hero) —
        /// renderer belum memakainya.
        /// </summary>
        public void SetAnimClips(string[] clipBasenames)
        {
            if (clipBasenames == null || clipBasenames.Length == 0) { AnimPaths = null; return; }
            var list = new System.Collections.Generic.List<string>(clipBasenames.Length);
            for (int i = 0; i < clipBasenames.Length; i++)
            {
                string p = NxAssetLoader.AniFor(clipBasenames[i]);
                if (p != null) list.Add(p);
            }
            AnimPaths = list.Count > 0 ? list.ToArray() : null;
        }

        public void Clear()
        {
            HasAvatar = false;
            MeshStem = null;
            TextureStem = null;
            SkeletonPath = null;
            AnimPaths = null;
            LastError = null;
            if (_mr != null) _mr.enabled = false;
        }

        // ----------------------------------------------------------------- frame

        void LateUpdate()
        {
            if (!_built || !HasAvatar || !Active) return;
            _yaw += Time.deltaTime * 24f;
            if (_holder != null) _holder.transform.localRotation = Quaternion.Euler(0f, _yaw, 0f);
            if (_cam != null) _cam.Render();
        }

        void OnDestroy()
        {
            if (_mesh != null) Destroy(_mesh);
            if (_mat != null) Destroy(_mat);
            if (_rt != null) { _rt.Release(); Destroy(_rt); }
        }
    }
}