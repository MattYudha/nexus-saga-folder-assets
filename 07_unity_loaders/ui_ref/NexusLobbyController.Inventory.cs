using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace Nexus
{
    /// <summary>
    /// F2 (docs/37): halaman INVENTORY — tab Kosmetik / Gear / Hero, data asli /api/me/inventory + /api/catalog.
    /// Dibangun dari kode (bukan LobbyMain.uxml).
    ///
    /// Fase 4:
    ///  - Thumbnail PNG asli (NxAssetLoader) menggantikan kotak huruf warna-warni
    ///    untuk kosmetik, gear, dan hero. Kotak huruf tetap jadi fallback bila
    ///    stem-nya kosong (20 kosmetik lama 2001..2110 + 8 gear bawaan TITAN-01/PULSE-X
    ///    memang tidak punya mesh di korpus).
    ///  - Gear: satu bucket per (heroId, slot) supaya SEMUA gear yang dimiliki tampil,
    ///    bukan cuma yang terpasang. Dulu O(hero × 4 × seluruh gear), sekarang O(gear).
    ///  - Panel "DIPAKAI": preview avatar 3D nyata (<see cref="NxAvatarPreview"/>)
    ///    memakai .glb + tekstur PNG skala 0.01 — bukan kotak collider lagi.
    ///    .skl/.ani sudah di-resolve (slot Fase 5) tapi belum dirender.
    /// </summary>
    public sealed partial class NexusLobbyController
    {
        private static readonly string[] InvCosSlots = { "Hair", "Face", "Top", "Bottom", "Shoes", "Set", "Back", "HeadAcc", "Badge", "Aura" };
        private static readonly string[] InvGearSlots = { "Weapon", "Armor", "Helmet", "Trinket" };

        private VisualElement _invPage, _invGrid, _invWorn, _invFilters, _avatarView, _avatarPickers;
        private Label _invMsg, _avatarNote, _avatarTitle;
        private readonly List<Label> _invTabs = new List<Label>();
        private int _invTab;               // 0 kosmetik, 1 gear, 2 hero
        private string _invSlot = "";      // filter slot kosmetik ("" = semua)
        private bool _invBusy;

        // ---- Fase 4: preview avatar 3D ----
        private NxAvatarPreview _avatar;
        private int _avatarHeroId = -1;    // hero yang dipratinjau (-1 = hero pertama yang dimiliki)
        private string _avatarKey;         // stem yang sedang tampil, supaya tidak rebuild tiap render

        private void OpenInventory()
        {
            if (_invPage == null) BuildInventoryPage();
            if (_invPage == null) return;
            ShowEl(_invPage, true);
            _invPage.BringToFront();
            SetInvMsg("Memuat inventory...");
            LoadInventory();
        }

        private async void LoadInventory()
        {
            var b = game != null ? game.Backend : null;
            if (b == null || !b.LoggedIn) { SetInvMsg("Masuk dulu untuk melihat inventory."); return; }
            await b.GetCatalogAsync();
            var inv = await b.GetInventoryAsync();
            if (inv == null || b.Catalog == null) { SetInvMsg("Gagal memuat inventory. Coba lagi."); return; }
            SetInvMsg("");
            RenderInventory();
        }

        private void BuildInventoryPage()
        {
            var host = _heroCollPage != null ? _heroCollPage.parent : _root;
            if (host == null) return;
            _invPage = new VisualElement { name = "inventory-page" };
            _invPage.AddToClassList("nxl-fullpage");
            var bg = new VisualElement { pickingMode = PickingMode.Ignore }; bg.AddToClassList("nxl-lobby-bg"); _invPage.Add(bg);

            var back = new Button(() => ShowEl(_invPage, false)) { name = "inv-back" };
            back.AddToClassList("nxl-back-btn");
            var bi = new Label("<"); bi.AddToClassList("nxl-back-ic"); back.Add(bi);
            var bl = new Label("Kembali"); bl.AddToClassList("nxl-back-lbl"); back.Add(bl);
            _invPage.Add(back);

            var title = new Label("INVENTORY"); title.AddToClassList("nxl-prof-title"); title.style.marginLeft = 20; _invPage.Add(title);

            var row = new VisualElement(); row.AddToClassList("nxl-row"); row.AddToClassList("nxl-inv-row"); _invPage.Add(row);

            var side = new VisualElement(); side.AddToClassList("nxl-set-sidebar"); row.Add(side);
            string[] tabs = { "Kosmetik", "Gear", "Hero" };
            for (int i = 0; i < tabs.Length; i++)
            {
                int idx = i;
                var t = new Label(tabs[i]); t.AddToClassList("nxl-set-navitem");
                t.RegisterCallback<ClickEvent>(_ => { _invTab = idx; RenderInventory(); });
                _invTabs.Add(t); side.Add(t);
            }

            var main = new VisualElement(); main.AddToClassList("nxl-inv-main"); row.Add(main);
            _invFilters = new VisualElement(); _invFilters.AddToClassList("nxl-inv-filters"); main.Add(_invFilters);
            _invMsg = new Label(""); _invMsg.AddToClassList("nxl-inv-msg"); main.Add(_invMsg);
            var scroll = new ScrollView(ScrollViewMode.Vertical); scroll.AddToClassList("nxl-inv-scroll"); main.Add(scroll);
            _invGrid = new VisualElement(); _invGrid.AddToClassList("nxl-inv-grid"); scroll.Add(_invGrid);

            var worn = new VisualElement(); worn.AddToClassList("nxl-inv-worn"); row.Add(worn);
            var wt = new Label("DIPAKAI"); wt.AddToClassList("nxl-inv-worn-title"); worn.Add(wt);

            // Panel DIPAKAI kini IDENTIK di KETIGA tab. Hero pembanding dipilih lewat
            // chip di sini — dulu hanya tab Gear/Hero yang punya chip "Pratinjau 3D",
            // sehingga di tab Kosmetik tidak ada cara mengganti hero yang dipratinjau
            // dan panelnya terasa "hilang" dibanding dua tab lain.
            _avatarTitle = new Label(""); _avatarTitle.AddToClassList("nxl-avatar-title"); worn.Add(_avatarTitle);
            _avatarPickers = new VisualElement(); _avatarPickers.AddToClassList("nxl-avatar-pickers"); worn.Add(_avatarPickers);

            // Fase 4: viewport 3D. isinya RenderTexture dari NxAvatarPreview (lihat UpdateAvatarPreview).
            _avatarView = new VisualElement(); _avatarView.AddToClassList("nxl-avatar-view"); worn.Add(_avatarView);
            _avatarNote = new Label(""); _avatarNote.AddToClassList("nxl-inv-note"); worn.Add(_avatarNote);

            _invWorn = new VisualElement(); worn.Add(_invWorn);

            host.Add(_invPage);
            ShowEl(_invPage, false);
        }

        private void SetInvMsg(string m)
        {
            if (_invMsg == null) return;
            _invMsg.text = m ?? "";
            ShowEl(_invMsg, !string.IsNullOrEmpty(m));
        }

        private void RenderInventory()
        {
            var b = game != null ? game.Backend : null;
            if (_invPage == null || b == null || b.Inventory == null || b.Catalog == null) return;
            for (int i = 0; i < _invTabs.Count; i++) _invTabs[i].EnableInClassList("nxl-tab--active", i == _invTab);
            _invGrid.Clear(); _invFilters.Clear();
            if (_invTab == 0) RenderCosmetics(b);
            else if (_invTab == 1) RenderGear(b);
            else RenderHeroes(b);
            RenderWorn(b);
            RenderAvatarPickers(b);
            UpdateAvatarPreview(b);
        }

        /// <summary>
        /// Chip pemilih hero di panel DIPAKAI — sama di ketiga tab. Klik = pratinjau
        /// hero itu. Hero yang belum punya .glb tetap bisa dipilih (fallback portrait).
        /// </summary>
        private void RenderAvatarPickers(NexusBackend b)
        {
            if (_avatarPickers == null) return;
            _avatarPickers.Clear();
            var heroes = b.Inventory != null ? b.Inventory.heroes ?? new NexusBackend.InvHero[0] : new NexusBackend.InvHero[0];
            if (heroes.Length == 0) { ShowEl(_avatarPickers, false); return; }
            ShowEl(_avatarPickers, true);
            foreach (var h in heroes)
            {
                var hd = b.HeroDef(h.heroId);
                var c = new Label(hd != null ? hd.name : "Hero " + h.heroId);
                c.AddToClassList("nxl-inv-chip");
                c.EnableInClassList("nxl-inv-chip--on", _avatarHeroId == h.heroId);
                int hid = h.heroId;
                c.RegisterCallback<ClickEvent>(_ => { _avatarHeroId = hid; RenderInventory(); });
                _avatarPickers.Add(c);
            }
        }

        // ---------- Kosmetik ----------
        private void RenderCosmetics(NexusBackend b)
        {
            AddFilterChip("Semua", "");
            foreach (var s in InvCosSlots) AddFilterChip(SlotLabel(s), s);

            int shown = 0;
            foreach (var own in b.Inventory.cosmetics ?? new NexusBackend.InvCosmetic[0])
            {
                var def = b.CosmeticDef(own.itemId);
                if (def == null || (_invSlot.Length > 0 && def.slot != _invSlot)) continue;
                _invGrid.Add(CosmeticCard(b, def, own));
                shown++;
            }
            if (shown == 0) SetInvMsg(_invSlot.Length > 0 ? "Belum punya item di slot ini. Beli di Shop." : "Inventory kosong.");
            else SetInvMsg(shown + " item kosmetik" + (_invSlot.Length > 0 ? " di slot " + SlotLabel(_invSlot) : "") + ".");
        }

        private void AddFilterChip(string text, string slot)
        {
            var c = new Label(text); c.AddToClassList("nxl-inv-chip");
            c.EnableInClassList("nxl-inv-chip--on", _invSlot == slot);
            c.RegisterCallback<ClickEvent>(_ => { _invSlot = slot; RenderInventory(); });
            _invFilters.Add(c);
        }

        private VisualElement CosmeticCard(NexusBackend b, NexusBackend.CatCosmetic def, NexusBackend.InvCosmetic own)
        {
            var card = new VisualElement(); card.AddToClassList("nxl-inv-card");
            card.EnableInClassList("nxl-inv-card--on", own.equipped);
            card.EnableInClassList("nxl-inv-card--expired", own.expired);

            // Fase 4d: render 3D kosmetik dulu; lembaran UV korpus hanya fallback.
            // Fallback = kotak huruf + tint katalog (20 kosmetik lama 2001..2110
            // memang tidak punya mesh di korpus).
            var icon = ItemArt("nxl-inv-icon", def.mesh, null);
            icon.style.backgroundColor = ParseTint(def.tint);
            if (!HasItemArt(def.mesh))
            {
                var glyph = new Label(SlotGlyph(def.slot)); glyph.AddToClassList("nxl-inv-glyph"); icon.Add(glyph);
            }
            card.Add(icon);

            var name = new Label(def.name); name.AddToClassList("nxl-inv-name"); card.Add(name);
            var meta = new Label(SlotLabel(def.slot) + " · " + RarityLabel(def.rarity));
            meta.AddToClassList("nxl-inv-meta"); meta.AddToClassList("nxl-inv-rar--" + (def.rarity ?? "Common").ToLowerInvariant()); card.Add(meta);
            var dur = new Label(DurationText(b, own)); dur.AddToClassList("nxl-inv-dur"); card.Add(dur);

            bool baseDefault = def.isDefault && IsBaseSlot(def.slot);
            Button btn;
            if (own.expired) { btn = new Button { text = "HABIS" }; btn.SetEnabled(false); }
            else if (own.equipped && baseDefault) { btn = new Button { text = "DIPAKAI" }; btn.SetEnabled(false); }
            else if (own.equipped) btn = new Button(() => DoEquip("cosmetic", def.itemId, false)) { text = "LEPAS" };
            else btn = new Button(() => DoEquip("cosmetic", def.itemId, true)) { text = "PAKAI" };
            btn.AddToClassList("nxl-btn"); btn.AddToClassList(own.equipped || own.expired ? "nxl-btn--gray" : "nxl-btn--blue");
            btn.AddToClassList("nxl-inv-btn");
            card.Add(btn);
            return card;
        }

        private string DurationText(NexusBackend b, NexusBackend.InvCosmetic own)
        {
            if (own.permanent) return "Permanen";
            if (own.expired) return "Masa sewa habis";
            long left = own.secondsLeft - (long)(Time.realtimeSinceStartup - b.InventoryFetchedAt);
            if (left <= 0) return "Masa sewa habis";
            long d = left / 86400, h = (left % 86400) / 3600, m = (left % 3600) / 60;
            return "Sisa " + (d > 0 ? d + "h " + h + "j" : h > 0 ? h + "j " + m + "m" : m + "m");
        }

        // ---------- Gear ----------
        private void RenderGear(NexusBackend b)
        {
            SetInvMsg("");

            // Bucket SATU kali jalan: "heroId|slot" → semua gear hero itu di slot tsb.
            // Sebelumnya loop bersarang (hero × 4 slot × seluruh gear) dan hanya
            // menampilkan gear yang terpasang; sekarang semua gear yang dimiliki tampil.
            var byHeroSlot = new Dictionary<string, List<NexusBackend.CatGear>>();
            var equipped = new Dictionary<string, NexusBackend.CatGear>();
            foreach (var g in b.Inventory.gear ?? new NexusBackend.InvGear[0])
            {
                var gd = b.GearDef(g.gearId);
                if (gd == null) continue;
                var k = gd.heroId + "|" + gd.slot;
                List<NexusBackend.CatGear> lst;
                if (!byHeroSlot.TryGetValue(k, out lst)) { lst = new List<NexusBackend.CatGear>(); byHeroSlot[k] = lst; }
                lst.Add(gd);
                if (g.equipped) equipped[k] = gd;
            }

            int totalGear = 0;
            foreach (var hero in b.Inventory.heroes ?? new NexusBackend.InvHero[0])
            {
                var hd = b.HeroDef(hero.heroId);
                var sec = new VisualElement(); sec.AddToClassList("nxl-inv-section");

                var head = new VisualElement(); head.AddToClassList("nxl-inv-gearhead"); sec.Add(head);
                var st = new Label((hd != null ? hd.name : "Hero " + hero.heroId) + " — Gear"); st.AddToClassList("nxl-inv-sectitle"); head.Add(st);
                int hid = hero.heroId;
                var pv = new Label("Pratinjau 3D"); pv.AddToClassList("nxl-inv-chip");
                pv.EnableInClassList("nxl-inv-chip--on", _avatarHeroId == hid);
                pv.RegisterCallback<ClickEvent>(_ => { _avatarHeroId = hid; UpdateAvatarPreview(b); });
                head.Add(pv);

                var slots = new VisualElement(); slots.AddToClassList("nxl-inv-gearrow"); sec.Add(slots);
                foreach (var slot in InvGearSlots)
                {
                    var k = hid + "|" + slot;
                    List<NexusBackend.CatGear> lst;
                    if (!byHeroSlot.TryGetValue(k, out lst)) lst = new List<NexusBackend.CatGear>();
                    NexusBackend.CatGear eq;
                    equipped.TryGetValue(k, out eq);

                    var cell = new VisualElement(); cell.AddToClassList("nxl-inv-gear");
                    var sl = new Label(GearSlotLabel(slot)); sl.AddToClassList("nxl-inv-meta"); cell.Add(sl);

                    if (lst.Count == 0)
                    {
                        var none = new Label("belum ada"); none.AddToClassList("nxl-inv-dur"); cell.Add(none);
                    }
                    else
                    {
                        var listEl = new VisualElement(); listEl.AddToClassList("nxl-inv-gearlist"); cell.Add(listEl);
                        foreach (var g in lst)
                        {
                            listEl.Add(GearItem(g, eq, hid, b));
                            totalGear++;
                        }
                    }
                    slots.Add(cell);
                }
                _invGrid.Add(sec);
            }

            SetInvMsg(totalGear > 0
                ? totalGear + " gear terpasang/terbawa. Gear memberi SKILL, bukan stat."
                : "Belum ada gear. Gear bawaan hero datang bersama hero — beli hero di Shop.");
        }

        /// <summary>Satu baris gear di dalam sel slot: thumbnail PNG + nama. Klik = pratinjau 3D hero-nya.</summary>
        private VisualElement GearItem(NexusBackend.CatGear g, NexusBackend.CatGear eq, int heroId, NexusBackend b)
        {
            var row = new VisualElement(); row.AddToClassList("nxl-inv-gearitem");
            if (eq != null && g.gearId == eq.gearId) row.AddToClassList("nxl-inv-gearitem--on");

            var art = ItemArt("nxl-inv-gearart", g.mesh, null);
            if (!HasItemArt(g.mesh))
            {
                // 8 gear bawaan TITAN-01/PULSE-X tidak punya stem di korpus → huruf slot.
                art.style.backgroundColor = new Color(0.34f, 0.39f, 0.49f);
                string lab = GearSlotLabel(g.slot);
                var gl = new Label(lab.Length > 0 ? lab.Substring(0, 1) : "?"); gl.AddToClassList("nxl-inv-glyph"); art.Add(gl);
            }
            row.Add(art);

            var nm = new Label(g.name + (eq != null && g.gearId == eq.gearId ? "  ✓" : "")); nm.AddToClassList("nxl-inv-gearname"); row.Add(nm);
            row.RegisterCallback<ClickEvent>(_ => { _avatarHeroId = heroId; UpdateAvatarPreview(b); });
            return row;
        }

        // ---------- Hero ----------
        private void RenderHeroes(NexusBackend b)
        {
            SetInvMsg("");
            foreach (var h in b.Inventory.heroes ?? new NexusBackend.InvHero[0])
            {
                var hd = b.HeroDef(h.heroId);
                var card = new VisualElement(); card.AddToClassList("nxl-inv-card");
                card.EnableInClassList("nxl-inv-card--on", _avatarHeroId == h.heroId);

                // Fase 4: PNG asli per hero, bukan lagi titan/pulse untuk semua.
                card.Add(HeroArt("nxl-inv-heroart", b, h.heroId));

                var n = new Label(hd != null ? hd.name : "Hero " + h.heroId); n.AddToClassList("nxl-inv-name"); card.Add(n);
                var a = new Label(hd != null ? hd.archetype : ""); a.AddToClassList("nxl-inv-meta"); card.Add(a);
                var m = new Label("Mastery Lv " + h.masteryLevel + " · " + SourceLabel(h.source)); m.AddToClassList("nxl-inv-dur"); card.Add(m);

                int hid = h.heroId;
                card.RegisterCallback<ClickEvent>(_ =>
                {
                    _avatarHeroId = hid;
                    foreach (var c in _invGrid.Children()) c.EnableInClassList("nxl-inv-card--on", ReferenceEquals(c, card));
                    UpdateAvatarPreview(b);
                });
                _invGrid.Add(card);
            }
        }

        // ---------- Panel "Dipakai" ----------
        private void RenderWorn(NexusBackend b)
        {
            _invWorn.Clear();
            var bySlot = new Dictionary<string, string>();
            foreach (var own in b.Inventory.cosmetics ?? new NexusBackend.InvCosmetic[0])
            {
                if (!own.equipped) continue;
                var def = b.CosmeticDef(own.itemId); if (def == null) continue;
                bySlot[def.slot] = def.name;
                if (def.occupiesSlots != null) foreach (var o in def.occupiesSlots) bySlot[o] = def.name + " (Set)";
            }
            foreach (var s in InvCosSlots)
            {
                if (s == "Set") continue;
                var r = new VisualElement(); r.AddToClassList("nxl-inv-wornrow");
                var k = new Label(SlotLabel(s)); k.AddToClassList("nxl-inv-meta"); r.Add(k);
                var v = new Label(bySlot.TryGetValue(s, out var nm) ? nm : "-"); v.AddToClassList("nxl-inv-wornval"); r.Add(v);
                _invWorn.Add(r);
            }
        }

        // ------------------------------------------------ preview avatar 3D (Fase 4)

        private NxAvatarPreview EnsureAvatarPreview()
        {
            if (_avatar != null) return _avatar;
            // Sama seperti FriendVFX: GameObject di root scene, di-layer sendiri, kameranya
            // me-render ke RenderTexture yang lalu dipasang sebagai backgroundImage.
            var go = new GameObject("NxAvatarPreview");
            _avatar = go.AddComponent<NxAvatarPreview>();
            return _avatar;
        }

        /// <summary>
        /// Tampilkan body mesh hero di panel DIPAKAI. Hero yang dipakai = yang dipilih
        /// user (chip di panel ini, tab Hero, atau chip "Pratinjau 3D" di tab Gear);
        /// kalau belum ada, hero pertama yang dimiliki — jadi akun yang cuma punya
        /// TITAN-01 tetap bisa melihat sesuatu.
        /// </summary>
        private void UpdateAvatarPreview(NexusBackend b)
        {
            if (_avatarView == null || b == null) return;

            var heroes = b.Inventory != null ? b.Inventory.heroes ?? new NexusBackend.InvHero[0] : new NexusBackend.InvHero[0];
            int heroId = _avatarHeroId;
            if (heroId < 0 && heroes.Length > 0) heroId = heroes[0].heroId;
            var hd = heroId >= 0 ? b.HeroDef(heroId) : null;
            string mesh = hd != null ? hd.mesh : "";
            string portrait = hd != null ? hd.portrait : "";

            if (_avatarTitle != null)
                _avatarTitle.text = hd != null ? "Pratinjau: " + hd.name : "Pratinjau: —";

            // KOTAK HITAM. Dulu RenderTexture dipasang sebagai backgroundImage
            // _avatarView di BARIS PERTAMA method ini lalu TIDAK PERNAH dilepas di
            // jalur tanpa-mesh — dan RT yang belum pernah dirender kamera isinya
            // hitam. Itulah kotak hitam di TITAN-01/PULSE-X walaupun catatannya
            // bilang "portrait dipakai sebagai pengganti".
            //
            // Sekarang RT/TIDAK pernah menempel di _avatarView: keduanya selalu
            // anak di dalam _avatarView, dan _avatarView.Clear() di atas menghapus
            // yang lama. (StyleBackground juga tidak punya anggota "None", jadi
            // Clear() adalah satu-satunya cara reset yang bersih.)
            _avatarView.Clear();

            if (!string.IsNullOrEmpty(mesh))
            {
                var av = EnsureAvatarPreview();
                av.Ensure();
                // Rebuild hanya saat hero/ganti stem, bukan tiap RenderInventory().
                string key = heroId + "|" + mesh + "|" + portrait;
                if (_avatarKey != key || av.Target == null)
                {
                    _avatarKey = key;
                    av.Show(mesh, portrait);
                }
                if (av.Target != null)
                {
                    var st = new VisualElement(); st.AddToClassList("nxl-avatar-stage");
                    st.style.backgroundImage = new StyleBackground(Background.FromRenderTexture(av.Target));
                    st.style.unityBackgroundScaleMode = ScaleMode.ScaleToFit;
                    _avatarView.Add(st);
                }
                av.Active = true;
                _avatarNote.text = QuickNote(hd, av, NxAssetLoader.GlbFor(mesh));
                return;
            }

            ClearSharedAvatar();

            // Tanpa body mesh (TITAN-01/PULSE-X = hero buatan Nexus; Human Man =
            // assembly.bodyMesh null, alasan UNKNOWN di docs/38) -> portrait.
            // Urutan: portrait 3D render Blender -> UV sheet korpus -> sprite
            // Resources TITAN-01/PULSE-X -> kotak huruf.
            Texture2D tex = hd != null ? NxAssetLoader.Portrait(NxAssetLoader.Slug(hd.name)) : null;
            string src = "portrait 3D render (ls-portraits)";
            if (tex == null && !string.IsNullOrEmpty(portrait))
            {
                tex = NxAssetLoader.Texture(portrait);
                src = "UV sheet korpus (" + portrait + ".png)";
            }
            var ph = new VisualElement(); ph.AddToClassList("nxl-avatar-fallback");
            if (tex != null)
            {
                ph.style.backgroundImage = new StyleBackground(Background.FromTexture2D(tex));
                ph.style.unityBackgroundScaleMode = ScaleMode.ScaleToFit;
            }
            else if (heroId == 0) ph.AddToClassList("nxl-hero-titan");
            else if (heroId == 1) ph.AddToClassList("nxl-hero-pulse");
            else
            {
                ph.style.backgroundColor = new Color(0.34f, 0.39f, 0.49f);
                var gl = new Label(hd != null && hd.name.Length > 0 ? hd.name.Substring(0, 1).ToUpperInvariant() : "?");
                gl.AddToClassList("nxl-inv-glyph");
                ph.Add(gl);
                src = "kotak huruf (tidak ada aset)";
            }
            _avatarView.Add(ph);

            _avatarNote.text = hd != null
                ? hd.name + ": body mesh belum ada di korpus -> yang tampil: " + src + "."
                : heroes.Length > 0
                    ? "Pilih hero di chip \"Pratinjau\" di atas, atau klik hero (tab HERO) / chip \"Pratinjau 3D\" di tab Gear."
                    : "Belum punya hero — beli di Shop.";
        }

        /// <summary>
        /// Dipanggil dari <c>NexusLobbyController.Update()</c>: render 3D hanya saat
        /// halaman yang memakainya benar-benar terlihat (hemat — RT 512² + auto-rotate
        /// tiap frame). Overlay pratinjau cepat (layar Hero/Shop) ikut dihitung.
        /// </summary>
        private void TickAvatarPreview()
        {
            if (_avatar == null) return;
            bool invVis = _invPage != null && _invPage.resolvedStyle.display == DisplayStyle.Flex;
            bool qpVis = _qpPage != null && _qpPage.style.display == DisplayStyle.Flex;
            bool vis = invVis || qpVis;
            if (_avatar.Active != vis) _avatar.Active = vis;
        }

        private async void DoEquip(string kind, int id, bool equip)
        {
            var b = game != null ? game.Backend : null;
            if (b == null || _invBusy) return;   // guard klik ganda
            _invBusy = true;
            var (ok, err) = await b.EquipAsync(kind, id, equip);
            _invBusy = false;
            RenderInventory();
            if (!ok) SetInvMsg(err);
        }

        // ---------- helper ----------
        private static bool IsBaseSlot(string s) => s == "Hair" || s == "Face" || s == "Top" || s == "Bottom" || s == "Shoes";

        private static string SlotLabel(string s)
        {
            switch (s)
            {
                case "Hair": return "Rambut"; case "Face": return "Wajah"; case "Top": return "Atasan"; case "Bottom": return "Bawahan";
                case "Shoes": return "Sepatu"; case "Set": return "Set"; case "Back": return "Punggung"; case "HeadAcc": return "Aksesori Kepala";
                case "Badge": return "Lencana"; case "Aura": return "Aura"; default: return s;
            }
        }
        private static string SlotGlyph(string s)
        {
            switch (s)
            {
                case "Hair": return "R"; case "Face": return "W"; case "Top": return "A"; case "Bottom": return "B"; case "Shoes": return "S";
                case "Set": return "SET"; case "Back": return "P"; case "HeadAcc": return "K"; case "Badge": return "L"; case "Aura": return "AU"; default: return "?";
            }
        }
        private static string GearSlotLabel(string s)
        {
            switch (s) { case "Weapon": return "Senjata"; case "Armor": return "Armor"; case "Helmet": return "Helm"; case "Trinket": return "Trinket"; default: return s; }
        }
        private static string RarityLabel(string r)
        {
            switch (r) { case "Rare": return "Langka"; case "Epic": return "Epik"; case "Legendary": return "Legendaris"; default: return "Biasa"; }
        }
        private static string SourceLabel(string s)
        {
            switch (s) { case "Starter": return "Hero awal"; case "Gold": return "Dibeli (Gold)"; case "MiCash": return "Dibeli (Diamond)"; case "Event": return "Event"; case "Rotation": return "Rotasi gratis"; default: return s ?? ""; }
        }
        private static Color ParseTint(string hex)
        {
            if (!string.IsNullOrEmpty(hex) && ColorUtility.TryParseHtmlString(hex, out var c)) return c;
            return new Color(0.4f, 0.45f, 0.55f);
        }
    }
}