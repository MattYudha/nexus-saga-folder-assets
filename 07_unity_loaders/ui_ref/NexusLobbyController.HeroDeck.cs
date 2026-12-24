using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace Nexus
{
    /// <summary>
    /// F4 (docs/37): Hero Deck / Hero Collection dari data asli /api/me/loadout.
    /// Kartu hero: milik / rotasi gratis / terkunci (harga → Shop), mastery, filter arketipe.
    /// Strip deck: urutan hero (slot 1 = hero awal) → disimpan server, dipakai layar Pilih Hero di match.
    ///
    /// Fase 4: 221 hero. UI Toolkit tidak men-virtualisasi ScrollView, jadi grid
    /// dipaginasi (HeroPageSize) — render penuh 221 kartu + klik yang me-render
    /// ulang semuanya adalah penyebab lag yang reported. Klik kartu sekarang
    /// hanya mengubah kelas terpilih + panel detail.
    /// </summary>
    public sealed partial class NexusLobbyController
    {
        private static readonly string[] HeroFilters = { "Semua", "Brawler", "Gunner", "Support", "Bruiser", "Assassin" };

        /// <summary>Kartu per halaman. 221 hero → 4 halaman pada 60.</summary>
        private const int HeroPageSize = 60;

        private VisualElement _deckStrip, _heroDetail, _heroPager;
        private Label _deckMsg, _heroPagerLabel;
        private Button _heroPagerPrev, _heroPagerNext;
        private readonly List<Label> _heroFilterTabs = new List<Label>();
        private string _heroFilter = "Semua";
        private int _heroSel = -1;
        private int _heroPage;
        private bool _deckBusy, _deckLoaded;

        // Daftar hasil filter + elemen kartunya, supaya klik kartu TIDAK me-render
        // ulang seluruh grid (dulu: RenderHeroDeck() penuh tiap klik).
        private readonly List<NexusBackend.LoHero> _heroView = new List<NexusBackend.LoHero>();
        private readonly Dictionary<int, VisualElement> _heroCards = new Dictionary<int, VisualElement>();

        // Dipanggil tiap frame di menu: muat loadout sekali setelah login (urutan deck untuk layar Pilih Hero).
        private void HeroDeckTick()
        {
            var b = game != null ? game.Backend : null;
            if (b == null || !b.LoggedIn) { _deckLoaded = false; return; }
            if (_deckLoaded) return;
            _deckLoaded = true;
            LoadHeroDeck(false);
        }

        private void OpenHeroCollection()
        {
            if (_heroCollPage == null) return;
            EnsureHeroDeckUi();
            ShowEl(_heroCollPage, true);
            SetDeckMsg("Memuat hero...");
            LoadHeroDeck(true);
        }

        private async void LoadHeroDeck(bool render)
        {
            var b = game != null ? game.Backend : null;
            if (b == null || !b.LoggedIn) { SetDeckMsg("Masuk dulu untuk melihat hero."); return; }
            // Fase 4: portrait kartu hero datang dari KATALOG (CatHero.portrait),
            // bukan dari loadout — jadi katalog ikut dimuat di sini.
            await b.GetCatalogAsync();
            var r = await b.GetLoadoutAsync();
            if (!render) return;
            if (r == null) { SetDeckMsg("Gagal memuat hero. Coba lagi."); return; }
            SetDeckMsg("");
            RenderHeroDeck();
        }

        private void EnsureHeroDeckUi()
        {
            if (_deckStrip != null) return;
            var grid = _root.Q<VisualElement>("hero-coll-grid");
            var scroll = grid != null ? grid.parent : null;
            while (scroll != null && !(scroll is ScrollView)) scroll = scroll.parent;
            if (grid == null || scroll == null) return;

            // Filter arketipe (label sidebar dari UXML).
            var sidebar = scroll.parent != null ? scroll.parent.Q<VisualElement>(className: "nxl-set-sidebar") : null;
            if (sidebar != null)
                foreach (var l in sidebar.Query<Label>(className: "nxl-set-navitem").ToList())
                {
                    string key = l.text;
                    _heroFilterTabs.Add(l);
                    l.RegisterCallback<ClickEvent>(_ => { _heroFilter = key; _heroPage = 0; RenderHeroDeck(); });
                }

            var top = new VisualElement(); top.AddToClassList("nxl-deck-top");
            var t = new Label("HERO DECK"); t.AddToClassList("nxl-inv-worn-title"); top.Add(t);
            var hint = new Label("Slot 1 = hero awal di layar Pilih Hero. Ganti hero di match (H) berpindah ke slot berikutnya.");
            hint.AddToClassList("nxl-inv-meta"); top.Add(hint);
            _deckStrip = new VisualElement(); _deckStrip.AddToClassList("nxl-deck-strip"); top.Add(_deckStrip);
            _deckMsg = new Label(""); _deckMsg.AddToClassList("nxl-inv-msg"); top.Add(_deckMsg);

            // Paginasi (Fase 4). Sembunyi bila hasil filter <= 1 halaman.
            _heroPager = new VisualElement(); _heroPager.AddToClassList("nxl-hero-pager");
            _heroPagerPrev = new Button(() => { if (_heroPage > 0) { _heroPage--; RenderHeroDeck(); } }) { text = "< Sebelumnya" };
            _heroPagerPrev.AddToClassList("nxl-btn"); _heroPagerPrev.AddToClassList("nxl-btn--gray"); _heroPagerPrev.AddToClassList("nxl-inv-btn");
            _heroPagerLabel = new Label(""); _heroPagerLabel.AddToClassList("nxl-inv-meta");
            _heroPagerNext = new Button(() => { _heroPage++; RenderHeroDeck(); }) { text = "Berikutnya >" };
            _heroPagerNext.AddToClassList("nxl-btn"); _heroPagerNext.AddToClassList("nxl-btn--blue"); _heroPagerNext.AddToClassList("nxl-inv-btn");
            _heroPager.Add(_heroPagerPrev); _heroPager.Add(_heroPagerLabel); _heroPager.Add(_heroPagerNext);
            top.Add(_heroPager);
            ShowEl(_heroPager, false);

            scroll.contentContainer.Insert(0, top);

            _heroDetail = new VisualElement(); _heroDetail.AddToClassList("nxl-hero-detail");
            scroll.parent.Add(_heroDetail);
            ShowEl(_heroDetail, false);
        }

        private void SetDeckMsg(string m)
        {
            if (_deckMsg == null) return;
            _deckMsg.text = m ?? "";
            ShowEl(_deckMsg, !string.IsNullOrEmpty(m));
        }

        private NexusBackend.LoHero HeroById(int id)
        {
            var lo = game != null && game.Backend != null ? game.Backend.Loadout : null;
            if (lo == null) return null;
            foreach (var h in lo.heroes) if (h.heroId == id) return h;
            return null;
        }

        private void RenderHeroDeck()
        {
            var lo = game != null && game.Backend != null ? game.Backend.Loadout : null;
            var grid = _root.Q<VisualElement>("hero-coll-grid");
            if (lo == null || grid == null || _deckStrip == null) return;
            foreach (var tab in _heroFilterTabs) tab.EnableInClassList("nxl-tab--active", tab.text == _heroFilter);

            // Strip deck
            _deckStrip.Clear();
            for (int i = 0; i < lo.deckSize; i++)
            {
                var slot = new VisualElement(); slot.AddToClassList("nxl-deck-slot");
                var n = new Label("SLOT " + (i + 1) + (i == 0 ? "  ·  HERO AWAL" : "")); n.AddToClassList("nxl-deck-slotno"); slot.Add(n);
                var h = lo.heroDeck != null && i < lo.heroDeck.Length ? HeroById(lo.heroDeck[i]) : null;
                var nm = new Label(h != null ? h.name : "Kosong"); nm.AddToClassList("nxl-deck-slotname"); slot.Add(nm);
                _deckStrip.Add(slot);
            }
            if (lo.deckSize == 2 && lo.heroDeck != null && lo.heroDeck.Length == 2)
            {
                var swap = new Button(() => SaveDeck(new[] { lo.heroDeck[1], lo.heroDeck[0] })) { text = "TUKAR URUTAN" };
                swap.AddToClassList("nxl-btn"); swap.AddToClassList("nxl-btn--blue"); swap.AddToClassList("nxl-inv-btn");
                swap.SetEnabled(!_deckBusy);
                _deckStrip.Add(swap);
            }

            // Filter -> daftar view (dipakai paginasi + lompat halaman saat klik).
            _heroView.Clear();
            if (lo.heroes != null)
                foreach (var h in lo.heroes)
                {
                    if (_heroFilter != "Semua" && h.archetype != _heroFilter) continue;
                    _heroView.Add(h);
                }

            int pages = Mathf.Max(1, (_heroView.Count + HeroPageSize - 1) / HeroPageSize);
            if (_heroPage >= pages) _heroPage = pages - 1;
            if (_heroPage < 0) _heroPage = 0;

            // Kartu HALAMAN INI saja — bukan 221 sekaligus.
            grid.Clear();
            _heroCards.Clear();
            int start = _heroPage * HeroPageSize;
            int end = Mathf.Min(start + HeroPageSize, _heroView.Count);
            for (int i = start; i < end; i++)
            {
                var card = HeroCard(game.Backend, _heroView[i]);
                _heroCards[_heroView[i].heroId] = card;
                grid.Add(card);
            }
            if (_heroView.Count == 0)
            {
                var none = new Label("Belum ada hero " + _heroFilter + "."); none.AddToClassList("nxl-dim"); grid.Add(none);
            }

            if (_heroPager != null)
            {
                ShowEl(_heroPager, _heroView.Count > HeroPageSize);
                _heroPagerLabel.text = "Halaman " + (_heroPage + 1) + " / " + pages
                                     + "   ·   " + _heroView.Count + " hero"
                                     + (_heroFilter == "Semua" ? "" : "   ·   " + _heroFilter);
                _heroPagerPrev.SetEnabled(_heroPage > 0);
                _heroPagerNext.SetEnabled(_heroPage < pages - 1);
            }

            RenderHeroDetail();
        }

        /// <summary>Satu kartu hero. Klik = <see cref="SelectHero"/>, bukan render ulang penuh.</summary>
        private VisualElement HeroCard(NexusBackend b, NexusBackend.LoHero h)
        {
            var hero = h;
            var card = new VisualElement(); card.AddToClassList("nxl-rostercard");
            if (h.heroId == _heroSel) card.AddToClassList("nxl-rostercard--sel");
            if (!h.usable) card.AddToClassList("nxl-rostercard--locked");

            // Fase 4: PNG asli dari korpus REA, bukan lagi nxl-hero-titan/pulse
            // untuk semua hero. TITAN-01 & PULSE-X tetap lewat fallback USS.
            var art = HeroArt("nxl-rostercard-art", b, h.heroId);
            if (h.inDeck >= 0) { var d = new Label("DECK " + (h.inDeck + 1)); d.AddToClassList("nxl-rostercard-deck"); art.Add(d); }
            card.Add(art);

            var foot = new VisualElement(); foot.AddToClassList("nxl-rostercard-foot");
            var lbl = new Label(h.name); lbl.AddToClassList("nxl-rostercard-name"); foot.Add(lbl);
            var arc = new Label(h.archetype); arc.AddToClassList("nxl-rostercard-arc"); foot.Add(arc);
            var st = new Label(HeroStatus(h)); st.AddToClassList("nxl-rostercard-status"); foot.Add(st);
            var bar = new VisualElement(); bar.AddToClassList("nxl-mastery-bar");
            var fill = new VisualElement(); fill.AddToClassList("nxl-mastery-fill");
            fill.style.width = Length.Percent(MasteryPct(h)); bar.Add(fill); foot.Add(bar);
            var ml = new Label("Mastery Lv " + h.masteryLevel); ml.AddToClassList("nxl-rostercard-mastery"); foot.Add(ml);
            card.Add(foot);

            card.RegisterCallback<ClickEvent>(_ => SelectHero(hero.heroId));
            return card;
        }

        /// <summary>
        /// Pilih hero tanpa me-render ulang seluruh grid: cukup ganti kelas
        /// terpilih + panel detail. Bila hero-nya ada di halaman lain, lompat dulu.
        /// </summary>
        private void SelectHero(int heroId)
        {
            if (_heroSel == heroId) { RenderHeroDetail(); return; }
            _heroSel = heroId;

            int page = -1;
            for (int i = 0; i < _heroView.Count; i++)
                if (_heroView[i].heroId == heroId) { page = i / HeroPageSize; break; }
            if (page >= 0 && page != _heroPage)
            {
                _heroPage = page;
                RenderHeroDeck();
                return;
            }
            foreach (var kv in _heroCards) kv.Value.EnableInClassList("nxl-rostercard--sel", kv.Key == heroId);
            RenderHeroDetail();
        }

        private static string HeroStatus(NexusBackend.LoHero h)
        {
            if (h.owned) return "DIMILIKI";
            if (h.rotationFree) return "ROTASI GRATIS";
            return FmtCur(h.priceGold) + " Gold / " + FmtCur(h.priceMiCash) + " Diamond";
        }

        private static float MasteryPct(NexusBackend.LoHero h)
        {
            if (h.masteryNext <= 0) return 100f;
            int prev = (h.masteryLevel - 1) * (h.masteryNext / Mathf.Max(1, h.masteryLevel));
            int span = h.masteryNext - prev;
            return span <= 0 ? 0f : Mathf.Clamp01((h.masteryXp - prev) / (float)span) * 100f;
        }

        private void RenderHeroDetail()
        {
            var h = HeroById(_heroSel);
            ShowEl(_heroDetail, h != null);
            if (h == null || _heroDetail == null) return;
            _heroDetail.Clear();
            var nm = new Label(h.name); nm.AddToClassList("nxl-shop-dlgname"); _heroDetail.Add(nm);
            var meta = new Label(h.archetype + "  ·  " + HeroStatus(h)); meta.AddToClassList("nxl-mail-meta"); _heroDetail.Add(meta);

            var mt = new Label("Mastery"); mt.AddToClassList("nxl-inv-worn-title"); _heroDetail.Add(mt);
            var mv = new Label("Level " + h.masteryLevel + (h.masteryNext > 0 ? "  ·  " + FmtCur(h.masteryXp) + " / " + FmtCur(h.masteryNext) + " XP" : "  ·  MAKS")
                               + "\n1 XP per detik main dengan hero ini.");
            mv.AddToClassList("nxl-mail-body"); _heroDetail.Add(mv);

            var gt = new Label("Gear"); gt.AddToClassList("nxl-inv-worn-title"); _heroDetail.Add(gt);
            if (h.gear != null)
                foreach (var g in h.gear)
                {
                    // Poin 4: gear di daftar ini adalah gear BAWAAN hero (katalog
                    // isDefault). Sebelum hero/gear-nya dimiliki, "(terpasang)"
                    // menyesatkan — ia belum mungkin terpasang di loadout kita.
                    // "(bawaan)" sampai dimiliki; "(terpasang)" hanya bilaowned
                    // DAN benar-benar terpasang.
                    string tag = !g.owned ? "  (bawaan)"
                                : g.equipped ? "  (terpasang)"
                                : "  (dimiliki)";
                    var gl = new Label(GearSlotLabel(g.slot) + ": " + g.name + tag);
                    gl.AddToClassList("nxl-hero-gear"); _heroDetail.Add(gl);
                }

            var btns = new VisualElement(); btns.AddToClassList("nxl-shop-btns"); _heroDetail.Add(btns);
            // Poin 2c: pratinjau 3D LANGSUNG dari layar Hero — sebelum membeli — supaya
            // kelihatan apakah .glb hero ini ter-render berwarna di RenderTexture.
            var pv = new Button(() => OpenQuickPreview(h.heroId)) { text = "PRATINJAU 3D" };
            pv.AddToClassList("nxl-btn"); pv.AddToClassList("nxl-btn--blue"); pv.AddToClassList("nxl-inv-btn");
            btns.Add(pv);
            var lo = game.Backend.Loadout;
            if (h.usable && lo != null && lo.heroDeck != null && lo.heroDeck.Length > 0 && lo.heroDeck[0] != h.heroId)
            {
                var first = new Button(() => SaveDeck(MakeFirst(lo.heroDeck, h.heroId, lo.deckSize))) { text = "JADIKAN HERO AWAL" };
                first.AddToClassList("nxl-btn"); first.AddToClassList("nxl-btn--blue"); first.AddToClassList("nxl-inv-btn");
                first.SetEnabled(!_deckBusy); btns.Add(first);
            }
            if (!h.owned)
            {
                var buy = new Button(() => { _shopTab = 2; OpenShop(); }) { text = "BELI DI SHOP" };
                buy.AddToClassList("nxl-btn"); buy.AddToClassList("nxl-btn--blue"); buy.AddToClassList("nxl-inv-btn"); btns.Add(buy);
            }
        }

        private static int[] MakeFirst(int[] deck, int heroId, int size)
        {
            var list = new List<int> { heroId };
            foreach (var x in deck) if (x != heroId && list.Count < size) list.Add(x);
            return list.ToArray();
        }

        private async void SaveDeck(int[] deck)
        {
            var b = game != null ? game.Backend : null;
            if (_deckBusy || b == null) return;
            _deckBusy = true; RenderHeroDeck();
            var (ok, err) = await b.SaveDeckAsync(deck);
            _deckBusy = false;
            SetDeckMsg(ok ? "Deck disimpan." : err);
            RenderHeroDeck();
        }
    }
}