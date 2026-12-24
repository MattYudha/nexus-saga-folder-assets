using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace PhotonBackend.Api.Services;

public sealed record PriceOption(string Currency, string Duration, int Amount);
public sealed record HeroDef(int HeroId, string Name, string Archetype, bool Starter, int? PriceGold, int? PriceMiCash, int GoldUnlockAfterDays, bool RotationFree, int ReleaseSeason, string Portrait, string Mesh);
public sealed record GearDef(int GearId, int HeroId, string Slot, string Name, string SkillStateId, bool IsDefault, string Mesh);
public sealed record CosmeticDef(int ItemId, string Slot, string Name, string Rarity, bool IsDefault, string Tint, string[] OccupiesSlots, PriceOption[] Prices, string Mesh);

/// <summary>
/// F2 (docs/37): katalog item = DATA SERVER (Data/Catalog/catalog.json, embedded), bukan hardcode di kode.
/// Dimuat sekali; <see cref="Hash"/> = sha256 isi file → klien bisa cache (ETag).
/// </summary>
public static class Catalog
{
    public static readonly string[] CosmeticSlots = { "Hair", "Face", "Top", "Bottom", "Shoes", "Set", "Back", "HeadAcc", "Badge", "Aura" };
    public static readonly string[] GearSlots = { "Weapon", "Armor", "Helmet", "Trinket" };

    private static readonly Lazy<Loaded> _data = new(Load);
    private sealed record Loaded(int Version, string Hash, string Json, HeroDef[] Heroes, GearDef[] Gear, CosmeticDef[] Cosmetics);

    public static int Version => _data.Value.Version;
    public static string Hash => _data.Value.Hash;
    public static IReadOnlyList<HeroDef> Heroes => _data.Value.Heroes;
    public static IReadOnlyList<GearDef> Gear => _data.Value.Gear;
    public static IReadOnlyList<CosmeticDef> Cosmetics => _data.Value.Cosmetics;

    public static HeroDef? Hero(int id) => Heroes.FirstOrDefault(h => h.HeroId == id);
    public static GearDef? GearById(int id) => Gear.FirstOrDefault(g => g.GearId == id);
    public static CosmeticDef? Cosmetic(int id) => Cosmetics.FirstOrDefault(c => c.ItemId == id);

    /// <summary>Slot yang ditempati item (Set → Top+Bottom+Set).</summary>
    public static IEnumerable<string> Occupies(CosmeticDef c) =>
        c.OccupiesSlots.Length > 0 ? c.OccupiesSlots.Append(c.Slot) : new[] { c.Slot };

    private static Loaded Load()
    {
        var asm = typeof(Catalog).Assembly;
        var name = asm.GetManifestResourceNames().Single(n => n.EndsWith("catalog.json", StringComparison.OrdinalIgnoreCase));
        using var s = asm.GetManifestResourceStream(name)!;
        using var r = new StreamReader(s, Encoding.UTF8);
        string json = r.ReadToEnd();
        string hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(json)))[..16].ToLowerInvariant();

        using var doc = JsonDocument.Parse(json);
        var root = doc.RootElement;
        var priceSets = new Dictionary<string, PriceOption[]>();
        if (root.TryGetProperty("priceSets", out var ps))
            foreach (var p in ps.EnumerateObject())
                priceSets[p.Name] = p.Value.EnumerateArray().Select(o => new PriceOption(
                    o.GetProperty("currency").GetString()!, o.GetProperty("duration").GetString()!,
                    o.GetProperty("amount").GetInt32())).ToArray();

        var heroes = root.GetProperty("heroes").EnumerateArray().Select(h => new HeroDef(
            h.GetProperty("heroId").GetInt32(), h.GetProperty("name").GetString()!, h.GetProperty("archetype").GetString()!,
            Bool(h, "starter"), Int(h, "priceGold"), Int(h, "priceMiCash"), Int(h, "goldUnlockAfterDays") ?? 0,
            Bool(h, "rotationFree"), Int(h, "releaseSeason") ?? 1,
            h.TryGetProperty("portrait", out var po) ? po.GetString() ?? "" : "",
            h.TryGetProperty("mesh", out var hm) ? hm.GetString() ?? "" : "")).ToArray();

        var gear = root.GetProperty("gear").EnumerateArray().Select(g => new GearDef(
            g.GetProperty("gearId").GetInt32(), g.GetProperty("heroId").GetInt32(), g.GetProperty("slot").GetString()!,
            g.GetProperty("name").GetString()!, g.GetProperty("skillStateId").GetString()!, Bool(g, "isDefault"),
            g.TryGetProperty("mesh", out var gm) ? gm.GetString() ?? "" : "")).ToArray();

        var cos = root.GetProperty("cosmetics").EnumerateArray().Select(c => new CosmeticDef(
            c.GetProperty("itemId").GetInt32(), c.GetProperty("slot").GetString()!, c.GetProperty("name").GetString()!,
            c.TryGetProperty("rarity", out var ra) ? ra.GetString()! : "Common", Bool(c, "isDefault"),
            c.TryGetProperty("tint", out var t) ? t.GetString()! : "#888888",
            c.TryGetProperty("occupiesSlots", out var os) ? os.EnumerateArray().Select(x => x.GetString()!).ToArray() : Array.Empty<string>(),
            c.TryGetProperty("prices", out var pr) && pr.ValueKind == JsonValueKind.String && priceSets.TryGetValue(pr.GetString()!, out var set)
                ? set : Array.Empty<PriceOption>(),
            c.TryGetProperty("mesh", out var cm) ? cm.GetString() ?? "" : "")).ToArray();

        // Validasi integritas data (gagal cepat saat startup/tes, bukan di tengah transaksi).
        foreach (var c in cos)
            if (Array.IndexOf(CosmeticSlots, c.Slot) < 0) throw new InvalidDataException($"catalog: slot kosmetik tak dikenal '{c.Slot}' (item {c.ItemId})");
        foreach (var g in gear)
            if (Array.IndexOf(GearSlots, g.Slot) < 0 || heroes.All(h => h.HeroId != g.HeroId)) throw new InvalidDataException($"catalog: gear {g.GearId} tidak valid");
        if (cos.Select(c => c.ItemId).Distinct().Count() != cos.Length || gear.Select(g => g.GearId).Distinct().Count() != gear.Length)
            throw new InvalidDataException("catalog: id duplikat");

        return new Loaded(root.GetProperty("version").GetInt32(), hash, json, heroes, gear, cos);
    }

    private static bool Bool(JsonElement e, string n) => e.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.True;
    private static int? Int(JsonElement e, string n) => e.TryGetProperty(n, out var v) && v.ValueKind == JsonValueKind.Number ? v.GetInt32() : null;
}
