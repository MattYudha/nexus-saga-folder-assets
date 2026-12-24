using System;
using System.Collections.Generic;
using System.IO;
using Photon.Deterministic;
using Quantum;
using UnityEditor;
using UnityEngine;

namespace Nexus.EditorTools
{
    /// <summary>
    /// Baker combat_moves.json (hasil tools/build_catalog.py) → Quantum AssetObject:
    /// NxMoveAsset per move, NxHeroConfig per hero, satu NxRoster. Aset lama di-update di tempat
    /// (AssetGuid stabil), aset move/hero yang hilang dari JSON dihapus.
    /// Otomatis jalan saat combat_moves.json di-import; manual: menu Nexus ▸ Bake Combat Moves.
    /// </summary>
    public static class NexusMoveBaker
    {
        public const string JsonPath = "Assets/QuantumUser/Data/combat_moves.json";
        public const string OutDir = "Assets/QuantumUser/Resources/NexusHeroes";
        public const string RosterPath = OutDir + "/NexusRoster.asset";

#pragma warning disable 0649
        [Serializable] private class Ev { public int tick; public string type; public string param; }
        [Serializable] private class Mv
        {
            public string moveId; public int kindId;
            public int startupTicks, activeTicks, recoveryTicks, cooldownTicks;
            public bool groundOnly, allowedInCritical, isSkill;
            public int hitStunTicks, hitPauseTicks, projectileLife, dashTicks, invulnTicks;
            public long damageRaw, knockbackRaw, launchUpRaw, rangeRaw, projectileSpeedRaw;
            public Ev[] events;
        }
        [Serializable] private class Ai { public int styleId; public long retreatRange2Raw, advanceRange2Raw, attackRange2Raw; public int attackInterval; }
        [Serializable] private class Hr
        {
            public int heroId; public string name, archetype, tagline, portrait;
            public string[] controls; public string attack, skill; public Ai ai;
        }
        [Serializable] private class Doc { public int version, deckSize; public Hr[] heroes; public Mv[] moves; }
#pragma warning restore 0649

        [MenuItem("Nexus/Bake Combat Moves")]
        public static void BakeMenu()
        {
            var n = Bake();
            Debug.Log("[NexusMoveBaker] selesai: " + n);
        }

        /// <summary>Return ringkasan "hero=N move=M". Lempar exception bila JSON tidak valid.</summary>
        public static string Bake()
        {
            if (!File.Exists(JsonPath)) throw new FileNotFoundException("jalankan python tools/build_catalog.py dulu", JsonPath);
            var doc = JsonUtility.FromJson<Doc>(File.ReadAllText(JsonPath));
            if (doc == null || doc.heroes == null || doc.moves == null) throw new InvalidDataException("combat_moves.json kosong/rusak");
            if (doc.deckSize != NxHeroes.DeckSize) throw new InvalidDataException($"deckSize {doc.deckSize} != NxHeroes.DeckSize {NxHeroes.DeckSize}");
            EnsureFolder(OutDir);

            var keep = new HashSet<string> { RosterPath };
            var moves = new Dictionary<string, NxMoveAsset>();
            foreach (var m in doc.moves)
            {
                string path = $"{OutDir}/Move_{m.moveId}.asset";
                var a = LoadOrCreate<NxMoveAsset>(path);
                a.MoveId = m.moveId;
                a.Kind = (NxMoveKind)m.kindId;
                a.StartupTicks = m.startupTicks; a.ActiveTicks = m.activeTicks;
                a.RecoveryTicks = m.recoveryTicks; a.CooldownTicks = m.cooldownTicks;
                a.GroundOnly = m.groundOnly; a.AllowedInCritical = m.allowedInCritical; a.IsSkill = m.isSkill;
                a.Damage = FP.FromRaw(m.damageRaw); a.Knockback = FP.FromRaw(m.knockbackRaw); a.LaunchUp = FP.FromRaw(m.launchUpRaw);
                a.HitStunTicks = m.hitStunTicks; a.HitPauseTicks = m.hitPauseTicks;
                a.Range = FP.FromRaw(m.rangeRaw);
                a.ProjectileSpeed = FP.FromRaw(m.projectileSpeedRaw); a.ProjectileLife = m.projectileLife;
                a.DashTicks = m.dashTicks; a.InvulnTicks = m.invulnTicks;
                var evs = m.events ?? Array.Empty<Ev>();
                a.Events = new NxMoveEvent[evs.Length];
                for (int i = 0; i < evs.Length; i++) a.Events[i] = new NxMoveEvent { Tick = evs[i].tick, Type = evs[i].type, Param = evs[i].param };
                EditorUtility.SetDirty(a);
                moves[m.moveId] = a; keep.Add(path);
            }

            var heroRefs = new List<AssetRef<NxHeroConfig>>();
            foreach (var h in doc.heroes)
            {
                if (!moves.TryGetValue(h.attack, out var atk)) throw new InvalidDataException($"hero {h.name}: move {h.attack} tidak ada");
                if (!moves.TryGetValue(h.skill, out var skl)) throw new InvalidDataException($"hero {h.name}: move {h.skill} tidak ada");
                string path = $"{OutDir}/Hero_{h.heroId:D3}.asset";
                var a = LoadOrCreate<NxHeroConfig>(path);
                a.HeroId = (byte)h.heroId; a.DisplayName = h.name; a.Archetype = h.archetype;
                a.Tagline = h.tagline; a.PortraitKey = h.portrait;
                a.ControlHints = h.controls ?? Array.Empty<string>();
                a.Attack = atk.Guid; a.Skill = skl.Guid;
                a.AiStyle = (NxAiStyle)h.ai.styleId;
                a.AiRetreatRange2 = FP.FromRaw(h.ai.retreatRange2Raw);
                a.AiAdvanceRange2 = FP.FromRaw(h.ai.advanceRange2Raw);
                a.AiAttackRange2 = FP.FromRaw(h.ai.attackRange2Raw);
                a.AiAttackInterval = h.ai.attackInterval;
                EditorUtility.SetDirty(a);
                heroRefs.Add(a.Guid); keep.Add(path);
            }

            var roster = LoadOrCreate<NxRoster>(RosterPath);
            roster.Heroes = heroRefs.ToArray();
            EditorUtility.SetDirty(roster);

            // Hapus Move_/Hero_ yang tidak ada lagi di JSON.
            foreach (var guid in AssetDatabase.FindAssets("", new[] { OutDir }))
            {
                var p = AssetDatabase.GUIDToAssetPath(guid);
                var file = Path.GetFileName(p);
                if (!p.EndsWith(".asset") || keep.Contains(p)) continue;
                if (file.StartsWith("Move_") || file.StartsWith("Hero_")) AssetDatabase.DeleteAsset(p);
            }

            AssetDatabase.SaveAssets();
            Quantum.Editor.QuantumUnityDBUtilities.RefreshGlobalDB();
            return $"hero={doc.heroes.Length} move={doc.moves.Length}";
        }

        private static T LoadOrCreate<T>(string path) where T : AssetObject
        {
            var a = AssetDatabase.LoadAssetAtPath<T>(path);
            if (a == null)
            {
                a = ScriptableObject.CreateInstance<T>();
                AssetDatabase.CreateAsset(a, path);
            }
            // AssetGuid deterministik dari GUID Unity (sama dgn postprocessor Quantum) → AssetRef antar-aset valid seketika.
            var expected = Quantum.Editor.QuantumUnityDBUtilities.GetExpectedAssetGuid((UnityEngine.Object)a, out _);
            if (a.Identifier.Guid != expected) { a.Identifier.Guid = expected; EditorUtility.SetDirty(a); }
            return a;
        }

        private static void EnsureFolder(string path)
        {
            if (AssetDatabase.IsValidFolder(path)) return;
            var parent = Path.GetDirectoryName(path).Replace('\\', '/');
            EnsureFolder(parent);
            AssetDatabase.CreateFolder(parent, Path.GetFileName(path));
        }
    }

    /// <summary>Bake otomatis saat combat_moves.json berubah, atau bila roster belum ada setelah compile.</summary>
    public class NexusMoveBakerPostprocessor : AssetPostprocessor
    {
        private static void OnPostprocessAllAssets(string[] imported, string[] deleted, string[] moved, string[] movedFrom)
        {
            foreach (var p in imported)
                if (p == NexusMoveBaker.JsonPath) { Schedule(); return; }
        }

        [InitializeOnLoadMethod]
        private static void EnsureRoster()
        {
            EditorApplication.delayCall += () =>
            {
                if (File.Exists(NexusMoveBaker.JsonPath) && AssetDatabase.LoadAssetAtPath<NxRoster>(NexusMoveBaker.RosterPath) == null)
                    Schedule();
            };
        }

        private static void Schedule()
        {
            EditorApplication.delayCall += () =>
            {
                try { Debug.Log("[NexusMoveBaker] auto-bake: " + NexusMoveBaker.Bake()); }
                catch (Exception ex) { Debug.LogError("[NexusMoveBaker] gagal: " + ex.Message); }
            };
        }
    }
}
