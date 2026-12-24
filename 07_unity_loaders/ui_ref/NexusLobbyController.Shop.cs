using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace Nexus
{
    /// <summary>
    /// F3 (docs/37): halaman SHOP — tab Unggulan / Harian / Hero / Kosmetik / Gear / Bundle.
    /// Dialog konfirmasi: pilih durasi (7 Hari / 30 Hari / Permanen), harga, saldo sesudah beli.
    /// Guard klik ganda: tombol nonaktif selama proses + kunci idempotensi dibuat sekali per dialog.
    ///
    /// Fase 4:
    ///  - TAB GEAR (884 item dari katalog). Gear BUKAN listing /api/shop — semua
    ///    gear isDefault dan tidak punya harga — jadi tab ini membaca
    ///    NexusBackend.Catalog.gear, bukan b.Shop.listings.
    ///  - Thumbnail PNG asli (NxAssetLoader) menggantikan kotak huruf warna-warni.
    ///  - Grid dipaginasi: 221 hero + 405 kosmetik + 884 gear tidak muat sekaligus.
    /// </summary>
    public sealed partial class NexusLobbyController
    {
        private static readonly string[] ShopTabKeys = { "Featured", "Daily", "Hero", "Cosmetic", "Gear", "Bundle" };
        private static readonly string[] ShopTabNames = { "Unggulan", "Harian", "Hero", "Kosmetik", "Gear", "Bundle" };

        /// <summary>Item per halaman. 221/405/884 → beberapa halaman; grid UI Toolkit tidak divirtualisasi.</summary>
        private const int ShopPageSize = 40;

        private VisualElement _shopPage, _shopGrid, _shopDlg, _shopDlgOpts, _shopFilters, _shopPager;
        private Label _shopMsg, _shopWallet, _shopInfo, _shopDlgName, _shopDlgPrice, _shopDlgAfter, _shopDlgMsg, _shopPagerLabel;
        private Button _shopDlgBuy, _shopPagerPrev, _shopPagerNext;
        private readonly List<Label> _shopTabs = new List<Label>();
        private readonly List<Label> _shopGearChips = new List<Label>();
        private int _shopTab;
        /// <summary>Indeks halaman (0-based). BUKAN <see cref="_shopPage"/> — itu elemen VisualElement.</summary>
        private int _shopPageNo;
        private string _shopGearSlot = "";      // filter slot gear ("" = semua)
        private NexusBackend.ShopItem _shopSel;
        private int _shopOpt;
        private string _shopKey;
        private bool _shopBusy;

        private void OpenShop()
        {
            if (OpenShopV2()) return;   // Shop baru (design system) — NexusLobbyController.ShopV2.cs
            if (_shopPage == null) BuildShopPage();
            if (_shopPage == null) return;
            ShowEl(_shopPage, true);
            _shopPage.BringToFront();
            ShowEl(_shopDlg, false);
            SetShopMsg("Memuat toko...");
            LoadShop();
        }

        private async void LoadShop()
        {
            var b = game != null ? game.Backend : null;
            if (b == null || !b.LoggedIn) { SetShopMsg("Masuk dulu untuk membuka toko."); return; }
            // Fase 4: thumbnail + tab Gear butuh katalog (CatGear.mesh, CatHero.portrait).
            await b.GetCatalogAsync();
            var s = await b.GetShopAsync();
            if (s == null) { SetShopMsg("Gagal memuat toko. Coba lagi."); return; }
            SetShopMsg("");
            RenderShop();
            RefreshAccount();
        }

        private void BuildShopPage()
        {
            var host = _heroCollPage != null ? _heroCollPage.parent : _root;
            if (host == null) return;
            _shopPage = new VisualElement { name = "shop-page" };
            _shopPage.AddToClassList("nxl-fullpage");
            var bg = new VisualElement { pickingMode = PickingMode.Ignore }; bg.AddToClassList("nxl-lobby-bg"); _shopPage.Add(bg);

            var back = new Button(() => ShowEl(_shopPage, false)) { name = "shop-back" };
            back.AddToClassList("nxl-back-btn");
            var bi = new Label("<"); bi.AddToClassList("nxl-back-ic"); back.Add(bi);
            var bl = new Label("Kembali"); bl.AddToClassList("nxl-back-lbl"); back.Add(bl);
            _shopPage.Add(back);

            var head = new VisualElement(); head.AddToClassList("nxl-shop-head");
            var title = new Label("SHOP"); title.AddToClassList("nxl-prof-title"); head.Add(title);
            _shopWallet = new Label(""); _shopWallet.AddToClassList("nxl-shop-wallet"); head.Add(_shopWallet);
            _shopPage.Add(head);

            var row = new VisualElement(); row.AddToClassList("nxl-row"); row.AddToClassList("nxl-inv-row"); _shopPage.Add(row);
            var side = new VisualElement(); side.AddToClassList("nxl-set-sidebar"); row.Add(side);
            for (int i = 0; i < ShopTabNames.Length; i++)
            {
                int idx = i;
                var t = new Label(ShopTabNames[i]); t.AddToClassList("nxl-set-navitem");
                t.RegisterCallback<ClickEvent>(_ => { _shopTab = idx; _shopPageNo = 0; _shopGearSlot = ""; RenderShop(); });
                _shopTabs.Add(t); side.Add(t);
            }

            var main = new VisualElement(); main.AddToClassList("nxl-inv-main"); row.Add(main);
            _shopInfo = new Label(""); _shopInfo.AddToClassList("nxl-shop-info"); main.Add(_shopInfo);
            _shopMsg = new Label(""); _shopMsg.AddToClassList("nxl-inv-msg"); main.Add(_shopMsg);

            // Filter slot (khusus tab Gear).
            _shopFilters = new VisualElement(); _shopFilters.AddToClassList("nxl-inv-filters"); main.Add(_shopFilters);
            ShowEl(_shopFilters, false);

            var scroll = new ScrollView(ScrollViewMode.Vertical); scroll.AddToClassList("nxl-inv-scroll"); main.Add(scroll);
            _shopGrid = new VisualElement(); _shopGrid.AddToClassList("nxl-inv-grid"); scroll.Add(_shopGrid);

            BuildShopPager(main);
            BuildShopDialog();
            host.Add(_shopPage);
            ShowEl(_shopPage, false);
        }

        private void BuildShopPager(VisualElement main)
        {
            _shopPager = new VisualElement(); _shopPager.AddToClassList("nxl-hero-pager");
            _shopPagerPrev = new Button(() => { if (_shopPageNo > 0) { _shopPageNo--; RenderShop(); } }) { text = "< Sebelumnya" };
            _shopPagerPrev.AddToClassList("nxl-btn"); _shopPagerPrev.AddToClassList("nxl-btn--gray"); _shopPagerPrev.AddToClassList("nxl-inv-btn");
            _shopPagerLabel = new Label(""); _shopPagerLabel.AddToClassList("nxl-inv-meta");
            _shopPagerNext = new Button(() => { _shopPageNo++; RenderShop(); }) { text = "Berikutnya >" };
            _shopPagerNext.AddToClassList("nxl-btn"); _shopPagerNext.AddToClassList("nxl-btn--blue"); _shopPagerNext.AddToClassList("nxl-inv-btn");
            _shopPager.Add(_shopPagerPrev); _shopPager.Add(_shopPagerLabel); _shopPager.Add(_shopPagerNext);
            main.Add(_shopPager);
            ShowEl(_shopPager, false);
        }

        /// <summary>Tampilkan/sembunyikan paginasi + clamp halaman. Return halaman aktif.</summary>
        private int ShowShopPager(int total, string suffix)
        {
            int pages = Mathf.Max(1, (total + ShopPageSize - 1) / ShopPageSize);
            if (_shopPageNo >= pages) _shopPageNo = pages - 1;
            if (_shopPageNo < 0) _shopPageNo = 0;
            ShowEl(_shopPager, total > ShopPageSize);
            _shopPagerLabel.text = "Halaman " + (_shopPageNo + 1) + " / " + pages
                                 + "   ·   " + total + " item" + (string.IsNullOrEmpty(suffix) ? "" : "   ·   " + suffix);
            _shopPagerPrev.SetEnabled(_shopPageNo > 0);
            _shopPagerNext.SetEnabled(_shopPageNo < pages - 1);
            return _shopPageNo;
        }

        private void BuildShopDialog()
        {
            _shopDlg = new VisualElement { name = "shop-dialog" }; _shopDlg.AddToClassList("nxl-shop-dim");
            var box = new VisualElement(); box.AddToClassList("nxl-shop-dlg"); _shopDlg.Add(box);
            var t = new Label("KONFIRMASI PEMBELIAN"); t.AddToClassList("nxl-inv-worn-title"); box.Add(t);
            _shopDlgName = new Label(""); _shopDlgName.AddToClassList("nxl-shop-dlgname"); box.Add(_shopDlgName);
            var dl = new Label("Pilih durasi / harga"); dl.AddToClassList("nxl-inv-meta"); dl.style.unityTextAlign = TextAnchor.MiddleLeft; box.Add(dl);
            _shopDlgOpts = new VisualElement(); _shopDlgOpts.AddToClassList("nxl-shop-opts"); box.Add(_shopDlgOpts);
            _shopDlgPrice = new Label(""); _shopDlgPrice.AddToClassList("nxl-shop-line"); box.Add(_shopDlgPrice);
            _shopDlgAfter = new Label(""); _shopDlgAfter.AddToClassList("nxl-shop-line"); box.Add(_shopDlgAfter);
            _shopDlgMsg = new Label(""); _shopDlgMsg.AddToClassList("nxl-shop-err"); box.Add(_shopDlgMsg);
            var btns = new VisualElement(); btns.AddToClassList("nxl-shop-btns"); box.Add(btns);
            var cancel = new Button(() => { if (!_shopBusy) ShowEl(_shopDlg, false); }) { text = "BATAL" };
            cancel.AddToClassList("nxl-btn"); cancel.AddToClassList("nxl-btn--gray"); cancel.AddToClassList("nxl-inv-btn"); btns.Add(cancel);
            _shopDlgBuy = new Button(DoBuy) { text = "BELI" };
            _shopDlgBuy.AddToClassList("nxl-btn"); _shopDlgBuy.AddToClassList("nxl-btn--blue"); _shopDlgBuy.AddToClassList("nxl-inv-btn"); btns.Add(_shopDlgBuy);
            _shopPage.Add(_shopDlg);
            ShowEl(_shopDlg, false);
        }

        private void SetShopMsg(string m)
        {
            if (_shopMsg == null) return;
            _shopMsg.text = m ?? "";
            ShowEl(_shopMsg, !string.IsNullOrEmpty(m));
        }

        private void RenderShop()
        {
            var b = game != null ? game.Backend : null;
            if (_shopPage == null || b == null || b.Shop == null) return;
            for (int i = 0; i < _shopTabs.Count; i++) _shopTabs[i].EnableInClassList("nxl-tab--active", i == _shopTab);
            _shopWallet.text = "Gold " + FmtCur(b.Gold) + "   ·   Diamond " + FmtCur(b.MiCash);
            _shopGrid.Clear();
            _shopGearChips.Clear();

            string key = ShopTabKeys[_shopTab];
            if (key == "Daily")
            {
                long left = b.Shop.dailyResetSeconds - (long)(Time.realtimeSinceStartup - b.ShopFetchedAt);
                if (left < 0) left = 0;
                _shopInfo.text = "Rotasi harian berganti dalam " + (left / 3600) + "j " + (left % 3600 / 60) + "m (00:00 WIB)";
            }
            else _shopInfo.text = "";
            ShowEl(_shopInfo, _shopInfo.text.Length > 0);

            if (key == "Gear") { RenderGearTab(b); return; }
            ShowEl(_shopFilters, false);

            var view = new List<NexusBackend.ShopItem>();
            foreach (var it in b.Shop.listings ?? new NexusBackend.ShopItem[0])
            {
                if (it.categories == null || Array.IndexOf(it.categories, key) < 0) continue;
                view.Add(it);
            }

            ShowShopPager(view.Count, key == "Hero" ? "Hero" : key == "Cosmetic" ? "Kosmetik" : key);
            int start = _shopPageNo * ShopPageSize;
            int end = Mathf.Min(start + ShopPageSize, view.Count);
            for (int i = start; i < end; i++) _shopGrid.Add(ShopCard(b, view[i]));

            if (view.Count == 0) SetShopMsg(key == "Bundle" ? "Bundle segera hadir." : "Belum ada item di kategori ini.");
            else SetShopMsg("");
        }

        // ------------------------------------------------------------ tab Gear

        private void AddGearChip(string text, string slot)
        {
            var c = new Label(text); c.AddToClassList("nxl-inv-chip");
            c.EnableInClassList("nxl-inv-chip--on", _shopGearSlot == slot);
            c.RegisterCallback<ClickEvent>(_ => { _shopGearSlot = slot; _shopPageNo = 0; RenderShop(); });
            _shopGearChips.Add(c);
            _shopFilters.Add(c);
        }

        private void RenderGearTab(NexusBackend b)
        {
            ShowEl(_shopFilters, true);
            AddGearChip("Semua Slot", "");
            foreach (var s in InvGearSlots) AddGearChip(GearSlotLabel(s), s);

            var view = new List<NexusBackend.CatGear>();
            if (b.Catalog != null && b.Catalog.gear != null)
                foreach (var g in b.Catalog.gear)
                {
                    if (_shopGearSlot.Length > 0 && g.slot != _shopGearSlot) continue;
                    view.Add(g);
                }

            ShowShopPager(view.Count, _shopGearSlot.Length > 0 ? GearSlotLabel(_shopGearSlot) : "Gear (katalog)");
            int start = _shopPageNo * ShopPageSize;
            int end = Mathf.Min(start + ShopPageSize, view.Count);
            for (int i = start; i < end; i++) _shopGrid.Add(GearCard(b, view[i]));

            SetShopMsg(view.Count == 0 ? "Gear tidak ditemukan untuk filter ini."
                                       : "Gear memberi SKILL, bukan stat. Semua gear di katalog adalah bawaan hero.");
        }

        private VisualElement GearCard(NexusBackend b, NexusBackend.CatGear g)
        {
            var card = new VisualElement(); card.AddToClassList("nxl-inv-card");

            // Fase 4d: render 3D gear dulu; lembaran UV korpus hanya fallback.
            // Gear tanpa stem (8 bawaan TITAN-01/PULSE-X) tetap kotak huruf —
            // bukan dipaksa memakai gambar hero.
            if (HasItemArt(g.mesh))
                card.Add(ItemArt("nxl-inv-heroart", g.mesh, null));
            else
            {
                var icon = new VisualElement(); icon.AddToClassList("nxl-inv-icon");
                icon.style.backgroundColor = new Color(0.34f, 0.39f, 0.49f);
                string lab = GearSlotLabel(g.slot);
                var gl = new Label(lab.Length > 0 ? lab.Substring(0, 1) : "?"); gl.AddToClassList("nxl-inv-glyph"); icon.Add(gl);
                card.Add(icon);
            }

            var name = new Label(g.name); name.AddToClassList("nxl-inv-name"); card.Add(name);
            var hd = b.HeroDef(g.heroId);
            var meta = new Label(GearSlotLabel(g.slot) + " · " + (hd != null ? hd.name : "Hero " + g.heroId));
            meta.AddToClassList("nxl-inv-meta"); card.Add(meta);
            var dur = new Label(g.isDefault ? "Gear bawaan" : "Gear"); dur.AddToClassList("nxl-inv-dur"); card.Add(dur);
            return card;
        }

        // ------------------------------------------------------------ kartu listing

        private VisualElement ShopCard(NexusBackend b, NexusBackend.ShopItem it)
        {
            var card = new VisualElement(); card.AddToClassList("nxl-inv-card");
            if (it.type == "hero")
            {
                // Fase 4: PNG asli per hero (CatHero.portrait), bukan titan/pulse semua.
                card.Add(HeroArt("nxl-inv-heroart", b, it.refId));
            }
            else
            {
                var cd = b.CosmeticDef(it.refId);
                string mesh = cd != null ? cd.mesh : null;
                if (HasItemArt(mesh))
                    card.Add(ItemArt("nxl-inv-heroart", mesh, null));
                else
                {
                    var icon = new VisualElement(); icon.AddToClassList("nxl-inv-icon");
                    icon.style.backgroundColor = ParseTint(it.tint);
                    var g = new Label(SlotGlyph(it.slot)); g.AddToClassList("nxl-inv-glyph"); icon.Add(g);
                    card.Add(icon);
                }
            }
            var name = new Label(it.name); name.AddToClassList("nxl-inv-name"); card.Add(name);
            var meta = new Label(it.type == "hero" ? "Hero · " + it.archetype : SlotLabel(it.slot) + " · " + RarityLabel(it.rarity));
            meta.AddToClassList("nxl-inv-meta"); meta.AddToClassList("nxl-inv-rar--" + (it.rarity ?? "").ToLowerInvariant()); card.Add(meta);

            string status = it.owned == "permanent" ? "Dimiliki" : it.owned == "rented" ? "Disewa · sisa " + ShortLeft(it.secondsLeft) : it.owned == "expired" ? "Sewa habis" : "";
            var price = new Label(status.Length > 0 && it.owned == "permanent" ? status : PriceSummary(it) + (status.Length > 0 ? "\n" + status : ""));
            price.AddToClassList("nxl-inv-dur"); card.Add(price);

            var btns = new VisualElement(); btns.AddToClassList("nxl-card-btns"); card.Add(btns);
            if (it.type == "hero")
            {
                // Poin 2c: pratinjau 3D SEBELUM beli. Kartu hero di Shop bisa diputar
                // tanpa memiliki hero-nya dulu — ini jawaban cepat "apakah .glb-nya
                // ter-render berwarna?" tanpa harus masuk Inventory.
                int hid = it.refId;
                var pv = new Button(() => OpenQuickPreview(hid)) { text = "LIHAT 3D" };
                pv.AddToClassList("nxl-btn"); pv.AddToClassList("nxl-btn--gray"); pv.AddToClassList("nxl-inv-btn");
                btns.Add(pv);
            }
            Button btn;
            if (it.owned == "permanent") { btn = new Button { text = "DIMILIKI" }; btn.SetEnabled(false); }
            else btn = new Button(() => OpenBuyDialog(it)) { text = it.owned == "rented" ? "PERPANJANG" : "BELI" };
            btn.AddToClassList("nxl-btn"); btn.AddToClassList(it.owned == "permanent" ? "nxl-btn--gray" : "nxl-btn--blue"); btn.AddToClassList("nxl-inv-btn");
            btns.Add(btn);
            return card;
        }

        private static string PriceSummary(NexusBackend.ShopItem it)
        {
            if (it.prices == null || it.prices.Length == 0) return "-";
            var p = it.prices[0];
            return "Mulai " + FmtCur(p.amount) + " " + CurName(p.currency) + (p.duration == "Permanent" ? "" : " / " + DurName(p.duration));
        }

        private void OpenBuyDialog(NexusBackend.ShopItem it)
        {
            _shopSel = it; _shopOpt = 0;
            _shopKey = Guid.NewGuid().ToString("N");   // satu kunci per dialog = klik ganda/retry tidak menagih dua kali
            _shopDlgName.text = it.name + (it.owned == "rented" ? "  (perpanjang sewa)" : "");
            _shopDlgMsg.text = "";
            RenderBuyDialog();
            ShowEl(_shopDlg, true);
            _shopDlg.BringToFront();
        }

        private void RenderBuyDialog()
        {
            var b = game != null ? game.Backend : null;
            if (b == null || _shopSel == null) return;
            _shopDlgOpts.Clear();
            for (int i = 0; i < _shopSel.prices.Length; i++)
            {
                int idx = i; var p = _shopSel.prices[i];
                var o = new Label(DurName(p.duration) + "\n" + FmtCur(p.amount) + " " + CurName(p.currency));
                o.AddToClassList("nxl-shop-opt"); o.EnableInClassList("nxl-shop-opt--on", i == _shopOpt);
                o.RegisterCallback<ClickEvent>(_ => { if (_shopBusy) return; _shopOpt = idx; _shopKey = Guid.NewGuid().ToString("N"); RenderBuyDialog(); });
                _shopDlgOpts.Add(o);
            }
            var sel = _shopSel.prices[_shopOpt];
            long bal = sel.currency == "gold" ? b.Gold : b.MiCash;
            long after = bal - sel.amount;
            _shopDlgPrice.text = "Harga: " + FmtCur(sel.amount) + " " + CurName(sel.currency);
            _shopDlgAfter.text = "Saldo " + CurName(sel.currency) + ": " + FmtCur(bal) + "  ->  " + (after < 0 ? "kurang " + FmtCur(-after) : FmtCur(after));
            _shopDlgAfter.EnableInClassList("nxl-shop-err", after < 0);
            bool can = after >= 0 && !_shopBusy;
            _shopDlgBuy.SetEnabled(can);
            if (after < 0 && !_shopBusy) _shopDlgMsg.text = "Saldo tidak cukup. " + (sel.currency == "gold" ? "Main match untuk dapat Gold." : "Top-up Diamond segera hadir.");
            else if (!_shopBusy && _shopDlgMsg.text.StartsWith("Saldo tidak cukup")) _shopDlgMsg.text = "";
        }

        private async void DoBuy()
        {
            var b = game != null ? game.Backend : null;
            if (b == null || _shopSel == null || _shopBusy) return;   // guard klik ganda
            _shopBusy = true; _shopDlgBuy.SetEnabled(false); _shopDlgBuy.text = "MEMPROSES...";
            var (ok, err, _) = await b.BuyAsync(_shopSel.listingId, _shopSel.prices[_shopOpt].index, _shopKey);
            _shopBusy = false; _shopDlgBuy.text = "BELI";
            if (!ok) { _shopDlgMsg.text = err; RenderBuyDialog(); return; }
            ShowEl(_shopDlg, false);
            SetShopMsg("");
            await b.GetShopAsync();
            RenderShop(); RefreshAccount();
            _shopInfo.text = "Berhasil membeli " + _shopSel.name + ". Pakai di Inventory.";
            ShowEl(_shopInfo, true);
        }

        private static string CurName(string c) => c == "gold" ? "Gold" : c == "micash" ? "Diamond" : c == "ticket" ? "Ticket" : c;
        private static string DurName(string d) => d == "D7" ? "7 Hari" : d == "D30" ? "30 Hari" : "Permanen";
        private static string ShortLeft(long s)
        {
            if (s <= 0) return "0m";
            long d = s / 86400, h = s % 86400 / 3600, m = s % 3600 / 60;
            return d > 0 ? d + "h " + h + "j" : h > 0 ? h + "j " + m + "m" : m + "m";
        }
    }
}