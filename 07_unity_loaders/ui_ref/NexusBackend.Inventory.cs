using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Threading.Tasks;
using UnityEngine;

namespace Nexus
{
    /// <summary>F2 (docs/37): katalog item + inventory + pasang/lepas. Katalog di-cache per hash.</summary>
    public sealed partial class NexusBackend
    {
        [Serializable] public sealed class PriceRow { public string currency; public string duration; public int amount; }
        [Serializable] public sealed class CatHero { public int heroId; public string name; public string archetype; public bool starter; public int priceGold; public int priceMiCash; public int goldUnlockAfterDays; public bool rotationFree; public string portrait; public string mesh; }
        // skillStateId = nama skill-state LS yang diberikan gear itu (884 nilai unik di
        // korpus). Penghubung gear -> skill untuk Fase 5; gear memberi SKILL, bukan stat.
        [Serializable] public sealed class CatGear { public int gearId; public int heroId; public string slot; public string name; public string skillStateId; public bool isDefault; public string mesh; }
        [Serializable] public sealed class CatCosmetic { public int itemId; public string slot; public string name; public string rarity; public bool isDefault; public string tint; public string[] occupiesSlots; public PriceRow[] prices; public string mesh; }
        [Serializable] public sealed class CatalogRes { public int version; public string hash; public CatHero[] heroes; public CatGear[] gear; public CatCosmetic[] cosmetics; }

        [Serializable] public sealed class InvHero { public int heroId; public string source; public int masteryLevel; public int masteryXp; }
        [Serializable] public sealed class InvGear { public int gearId; public bool equipped; }
        [Serializable] public sealed class InvCosmetic { public int itemId; public bool equipped; public bool permanent; public bool expired; public string expiresAt; public long secondsLeft; }
        [Serializable] public sealed class InventoryRes { public string catalogHash; public InvHero[] heroes; public InvGear[] gear; public InvCosmetic[] cosmetics; }
        [Serializable] private sealed class EquipReq { public string kind; public int id; public bool equip; }
        [Serializable] private sealed class InvErrRes { public string error; }
        

        public CatalogRes Catalog { get; private set; }
        public InventoryRes Inventory { get; private set; }
        public float InventoryFetchedAt { get; private set; }   // Time.realtimeSinceStartup saat inventory dimuat (hitung sisa sewa)

        /// <summary>Muat katalog (sekali; dimuat ulang bila hash inventory berbeda). null = gagal.</summary>
        public async Task<CatalogRes> GetCatalogAsync(bool force = false)
        {
            if (Catalog != null && !force) return Catalog;
            var res = await GetAsync("/api/catalog");
            if (res == null) return Catalog;
            try { Catalog = JsonUtility.FromJson<CatalogRes>(res); } catch { }
            return Catalog;
        }

        /// <summary>Muat inventory (server memberi item awal bila belum ada). null = gagal.</summary>
        public async Task<InventoryRes> GetInventoryAsync()
        {
            var res = await GetAsync("/api/me/inventory");
            if (res == null) return null;
            try { SetInventory(JsonUtility.FromJson<InventoryRes>(res)); } catch { return null; }
            if (Catalog == null || (Inventory != null && Inventory.catalogHash != Catalog.hash)) await GetCatalogAsync(true);
            return Inventory;
        }

        /// <summary>Pasang/lepas item. kind = "cosmetic" | "gear". Return (ok, pesan error).</summary>
        public async Task<(bool ok, string error)> EquipAsync(string kind, int id, bool equip)
        {
            var req = new HttpRequestMessage(HttpMethod.Post, "/api/me/equip")
            { Content = new StringContent(JsonUtility.ToJson(new EquipReq { kind = kind, id = id, equip = equip }), Encoding.UTF8, "application/json") };
            var (code, body) = await SendRawAsync(req, auth: true);
            if (code >= 200 && code < 300)
            {
                try { SetInventory(JsonUtility.FromJson<InventoryRes>(body)); } catch { }
                return (true, null);
            }
            string err = null;
            try { err = JsonUtility.FromJson<InvErrRes>(body)?.error; } catch { }
            return (false, string.IsNullOrEmpty(err) ? "Gagal (server tidak terjangkau)." : err);
        }

        private void SetInventory(InventoryRes inv)
        {
            if (inv == null) return;
            Inventory = inv; InventoryFetchedAt = Time.realtimeSinceStartup;
        }

        // Indeks O(1). Pencarian linear per kartu jadi O(n^2) begitu Shop tab
        // Gear (884) dan Hero Deck (221) merender ratusan kartu dalam satu frame.
        private CatalogRes _indexed;
        private Dictionary<int, CatHero> _heroIx;
        private Dictionary<int, CatGear> _gearIx;
        private Dictionary<int, CatCosmetic> _cosIx;

        private void EnsureCatalogIndex()
        {
            if (_heroIx != null && ReferenceEquals(_indexed, Catalog)) return;
            _indexed = Catalog;
            _heroIx = new Dictionary<int, CatHero>();
            _gearIx = new Dictionary<int, CatGear>();
            _cosIx = new Dictionary<int, CatCosmetic>();
            if (Catalog == null) return;
            if (Catalog.heroes != null) foreach (var h in Catalog.heroes) _heroIx[h.heroId] = h;
            if (Catalog.gear != null) foreach (var g in Catalog.gear) _gearIx[g.gearId] = g;
            if (Catalog.cosmetics != null) foreach (var c in Catalog.cosmetics) _cosIx[c.itemId] = c;
        }

        public CatCosmetic CosmeticDef(int id) { EnsureCatalogIndex(); CatCosmetic c; return _cosIx.TryGetValue(id, out c) ? c : null; }
        public CatGear GearDef(int id) { EnsureCatalogIndex(); CatGear g; return _gearIx.TryGetValue(id, out g) ? g : null; }
        public CatHero HeroDef(int id) { EnsureCatalogIndex(); CatHero h; return _heroIx.TryGetValue(id, out h) ? h : null; }
    }
}
