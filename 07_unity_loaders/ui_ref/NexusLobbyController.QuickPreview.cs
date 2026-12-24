using UnityEngine;
using UnityEngine.UIElements;

namespace Nexus
{
    /// <summary>
    /// Fase 4c (poin 2c): tombol "Pratinjau 3D" langsung dari layar HERO dan SHOP —
    /// SEBELUM membeli — supaya kelihatan apakah .glb hero itu benar-benar ter-render
    /// berwarna di RenderTexture, tanpa harus masuk Inventory dulu.
    ///
    /// Sengaja MEMAKAI ULANG instance <see cref="NxAvatarPreview"/> milik panel
    /// DIPAKAI (satu RenderTexture 512², bukan dua): <c>PreviewOrigin</c> dan layer
    /// preview bersifat statis, jadi dua holder sekaligus akan saling terlihat di
    /// kamera masing-masing. Halaman Inventory dan overlay ini tidak pernah terlihat
    /// bersamaan, jadi satu RT cukup — tinggal pindah <c>backgroundImage</c>-nya.
    /// <see cref="TickAvatarPreview"/> yang menyalakan/mematikan <c>Active</c>.
    /// </summary>
    public sealed partial class NexusLobbyController
    {
        private VisualElement _qpPage, _qpStage;
        private Label _qpName, _qpMeta, _qpNote;
        private int _qpHeroId = -1;

        /// <summary>Buka overlay pratinjau untuk <paramref name="heroId"/> (boleh hero yang belum dimiliki).</summary>
        private void OpenQuickPreview(int heroId)
        {
            if (_root == null) return;
            if (_qpPage == null) BuildQuickPreview();
            if (_qpPage == null) return;
            _qpHeroId = heroId;
            ShowEl(_qpPage, true);
            _qpPage.BringToFront();
            RefreshQuickPreview();
        }

        private void CloseQuickPreview()
        {
            ShowEl(_qpPage, false);
            // Active disetel ulang oleh TickAvatarPreview (berbasis halaman terlihat).
        }

        private void BuildQuickPreview()
        {
            var page = new VisualElement { name = "qp-page" };
            page.AddToClassList("nxl-qp-page");
            page.pickingMode = PickingMode.Position;

            var dlg = new VisualElement(); dlg.AddToClassList("nxl-qp-dlg"); page.Add(dlg);

            _qpName = new Label(""); _qpName.AddToClassList("nxl-qp-name"); dlg.Add(_qpName);
            _qpMeta = new Label(""); _qpMeta.AddToClassList("nxl-inv-meta"); dlg.Add(_qpMeta);

            _qpStage = new VisualElement(); _qpStage.AddToClassList("nxl-qp-stage"); dlg.Add(_qpStage);

            _qpNote = new Label(""); _qpNote.AddToClassList("nxl-qp-note"); dlg.Add(_qpNote);

            var btns = new VisualElement(); btns.AddToClassList("nxl-qp-btns"); dlg.Add(btns);
            var close = new Button(CloseQuickPreview) { text = "TUTUP" };
            close.AddToClassList("nxl-btn"); close.AddToClassList("nxl-btn--gray"); close.AddToClassList("nxl-inv-btn");
            btns.Add(close);

            _root.Add(page);
            _qpPage = page;
            ShowEl(page, false);
        }

        /// <summary>
        /// Isi overlay. Kalau hero punya <c>mesh</c> (.glb) → RenderTexture hidup
        /// dengan auto-rotate. Kalau tidak (TITAN-01/PULSE-X, Human Man) → portrait
        /// 3D hasil render Blender, lalu UV sheet korpus, lalu kotak huruf.
        /// </summary>
        private void RefreshQuickPreview()
        {
            var b = game != null ? game.Backend : null;
            if (_qpPage == null || _qpStage == null) return;
            var hd = b != null && _qpHeroId >= 0 ? b.HeroDef(_qpHeroId) : null;

            _qpName.text = hd != null ? hd.name : "Hero " + _qpHeroId;
            _qpMeta.text = hd != null ? hd.archetype : "";

            _qpStage.Clear();
            string mesh = hd != null ? hd.mesh : "";
            string portrait = hd != null ? hd.portrait : "";

            if (!string.IsNullOrEmpty(mesh))
            {
                var av = EnsureAvatarPreview();
                av.Ensure();
                // Rebuild hanya saat hero/stem berubah — _avatarKey dipakai bersama
                // dengan panel DIPAKAI, jadi keduanya tidak saling menimpa tiap frame.
                string key = _qpHeroId + "|" + mesh + "|" + portrait;
                if (_avatarKey != key || av.Target == null)
                {
                    _avatarKey = key;
                    av.Show(mesh, portrait);
                }
                av.Active = true;
                if (av.Target != null)
                {
                    var st = new VisualElement(); st.AddToClassList("nxl-qp-stageimg");
                    st.style.backgroundImage = new StyleBackground(Background.FromRenderTexture(av.Target));
                    st.style.unityBackgroundScaleMode = ScaleMode.ScaleToFit;
                    _qpStage.Add(st);
                }
                string glb = NxAssetLoader.GlbFor(mesh);
                _qpNote.text = QuickNote(hd, av, glb);
                return;
            }

            ClearSharedAvatar();

            // Urutan pengganti: portrait 3D render (Assets/NexusCache/ls-portraits) →
            // UV sheet korpus → kotak huruf.
            Texture2D t = hd != null ? NxAssetLoader.Portrait(NxAssetLoader.Slug(hd.name)) : null;
            string src = "portrait 3D render";
            if (t == null && !string.IsNullOrEmpty(portrait))
            {
                t = NxAssetLoader.Texture(portrait);
                src = "UV sheet korpus";
            }
            if (t != null)
            {
                var ph = new VisualElement(); ph.AddToClassList("nxl-qp-stageimg");
                ph.style.backgroundImage = new StyleBackground(Background.FromTexture2D(t));
                ph.style.unityBackgroundScaleMode = ScaleMode.ScaleToFit;
                _qpStage.Add(ph);
            }
            else
            {
                var glyph = new Label(hd != null && hd.name.Length > 0 ? hd.name.Substring(0, 1).ToUpperInvariant() : "?");
                glyph.AddToClassList("nxl-qp-glyph");
                _qpStage.Add(glyph);
                src = "kotak huruf";
            }
            _qpNote.text = (hd != null ? hd.name : "Hero " + _qpHeroId)
                           + ": body mesh belum ada di korpus (assembly.bodyMesh null / hero buatan Nexus)"
                           + " → yang tampil: " + src + ".";
        }

        /// <summary>Ringkasan kondisi render — jawaban langsung untuk "kenapa warnanya abu-abu?".</summary>
        private static string QuickNote(NexusBackend.CatHero hd, NxAvatarPreview av, string glb)
        {
            var sb = new System.Text.StringBuilder();
            sb.Append(hd != null ? hd.name : "?");
            sb.Append("  ·  ").Append(hd != null ? hd.mesh : "").Append(".glb");
            sb.Append(glb != null ? "  ·  file ADA" : "  ·  FILE TIDAK ADA di korpus");
            if (av.LastError != null) sb.Append("  ·  ").Append(av.LastError);
            sb.Append(av.HasAvatar ? "  ·  mesh ter-load" : "  ·  mesh GAGAL ter-load");
            sb.Append(av.TextureStem != null
                ? "  ·  tekstur " + av.TextureStem + (NxAssetLoader.Texture(av.TextureStem) != null ? " (ADA)" : " (TIDAK ADA → abu-abu)")
                : "  ·  tanpa tekstur");
            if (av.SkeletonPath != null) sb.Append("  ·  .skl siap (Fase 5)");
            if (av.AnimPaths != null && av.AnimPaths.Length > 0) sb.Append("  ·  ").Append(av.AnimPaths.Length).Append(" klip .ani");
            return sb.ToString();
        }

        /// <summary>Lepas preview 3D bersama — dipakai bila hero terpilih tidak punya .glb.</summary>
        private void ClearSharedAvatar()
        {
            if (_avatar != null) { _avatar.Clear(); _avatar.Active = false; }
            _avatarKey = null;
        }
    }
}