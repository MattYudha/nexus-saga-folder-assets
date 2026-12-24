using System;
using Photon.Deterministic;

namespace Quantum
{
    /// <summary>Akses roster/hero/move + eksekusi move generik. Satu-satunya jalur sim ke data hero.</summary>
    public static unsafe class NxHeroes
    {
        public const int DeckSize = 2;   // samakan dgn backend LoadoutService.DeckSize & array Deck di Nexus.qtn

        public static NxRoster Roster(Frame f)
        {
            var r = f.FindAsset(f.RuntimeConfig.NexusRoster);
            if (r == null) Log.Error("[Nexus] RuntimeConfig.NexusRoster kosong — jalankan Nexus ▸ Bake Combat Moves");
            return r;
        }

        public static int Count(Frame f)
        {
            var r = Roster(f);
            return r == null ? 0 : r.Heroes.Length;
        }

        public static NxHeroConfig At(Frame f, int index)
        {
            var r = Roster(f);
            if (r == null || r.Heroes.Length == 0) return null;
            return f.FindAsset(r.Heroes[index % r.Heroes.Length]);
        }

        public static NxHeroConfig Hero(Frame f, byte heroId)
        {
            var r = Roster(f);
            if (r == null) return null;
            for (int i = 0; i < r.Heroes.Length; i++)
            {
                var h = f.FindAsset(r.Heroes[i]);
                if (h != null && h.HeroId == heroId) return h;
            }
            return null;
        }

        public static NxMoveAsset Move(Frame f, NxHeroConfig hero, byte slot)
        {
            if (hero == null) return null;
            return f.FindAsset(slot == 0 ? hero.Attack : hero.Skill);
        }

        public static NxMoveAsset ActiveMove(Frame f, NxCombat* c) => Move(f, Hero(f, c->HeroId), c->MoveSlot);

        /// <summary>Deck: slot 0 = hero pilihan, sisanya diisi urutan roster (tanpa duplikat).</summary>
        public static void SetDeck(Frame f, NxCombat* c, byte firstHeroId)
        {
            c->Deck[0] = firstHeroId;
            int n = 1;
            var r = Roster(f);
            if (r != null)
                for (int i = 0; i < r.Heroes.Length && n < DeckSize; i++)
                {
                    var h = f.FindAsset(r.Heroes[i]);
                    if (h == null || h.HeroId == firstHeroId) continue;
                    c->Deck[n++] = h.HeroId;
                }
            c->DeckCount = (byte)n;
            c->DeckSlot = 0;
            c->HeroId = firstHeroId;
        }

        /// <summary>Hero yang paling lama dimainkan (statistik). Seri → slot terkecil.</summary>
        public static byte MainHero(NxCombat* c)
        {
            int best = 0;
            for (int i = 1; i < c->DeckCount; i++)
                if (c->SlotTicks[i] > c->SlotTicks[best]) best = i;
            return c->Deck[best];
        }

        /// <summary>Cek prasyarat move (tanah/Critical/cooldown).</summary>
        public static bool CanStart(NxCombat* c, NxMoveAsset m, byte slot)
        {
            if (m == null) return false;
            if (m.GroundOnly && c->Posture != 0) return false;
            if (!m.AllowedInCritical && c->Critical != 0) return false;
            return slot == 0 ? c->AttackCd == 0 : c->SkillCd == 0;
        }

        /// <summary>Mulai move: pasang cooldown, lalu startup atau langsung aktif.</summary>
        public static void Start(Frame f, NxCombat* c, NxMoveAsset m, byte slot)
        {
            if (m.CooldownTicks > 0)
            {
                if (slot == 0) c->AttackCd = (ushort)m.CooldownTicks;
                else c->SkillCd = (ushort)m.CooldownTicks;
            }
            c->MoveSlot = slot;
            c->PendingRecovery = (ushort)m.RecoveryTicks;
            if (m.StartupTicks > 0) { c->MoveStartup = (ushort)m.StartupTicks; return; }
            Activate(f, c, m);
        }

        /// <summary>Startup selesai → jendela aktif (melee/lunge) atau tembak (projectile).</summary>
        public static void Activate(Frame f, NxCombat* c, NxMoveAsset m)
        {
            switch (m.Kind)
            {
                case NxMoveKind.Lunge:
                    c->DashTime = (ushort)m.DashTicks;
                    c->Invuln = (byte)m.InvulnTicks;
                    c->AttackTime = (ushort)m.ActiveTicks;
                    break;
                case NxMoveKind.Projectile:
                    FireProjectile(f, c, m);
                    EndActive(c);
                    break;
                default:
                    c->AttackTime = (ushort)m.ActiveTicks;
                    break;
            }
        }

        /// <summary>Jendela aktif berakhir (habis/kontak/whiff) → recovery.</summary>
        public static void EndActive(NxCombat* c)
        {
            c->MoveRecovery = c->PendingRecovery;
            c->PendingRecovery = 0;
        }

        public static void ClearMove(NxCombat* c)
        {
            c->AttackTime = 0; c->MoveStartup = 0; c->MoveRecovery = 0; c->PendingRecovery = 0;
        }

        private static void FireProjectile(Frame f, NxCombat* c, NxMoveAsset m)
        {
            FPVector3 fwd = new FPVector3(FPMath.Sin(c->Yaw), 0, FPMath.Cos(c->Yaw));
            // Aim assist: arahkan peluru ke musuh terdekat DI DEPAN (jarak+cone). Karakter TIDAK berputar; peluru tetap lurus.
            FP bestD = NxTuning.AimAssistRange * NxTuning.AimAssistRange; FPVector3 aim = fwd; bool found = false;
            foreach (var (ve, vo) in f.Unsafe.GetComponentBlockIterator<NxCombat>())
            {
                if (vo->Team == c->Team) continue;
                FPVector3 to = vo->Pos - c->Pos; to.Y = 0;
                FP d2 = to.SqrMagnitude;
                if (d2 <= FP._0_10 || d2 > bestD) continue;
                FPVector3 dir = to.Normalized;
                if (FPVector3.Dot(fwd, dir) < NxTuning.AimAssistMinDot) continue;
                bestD = d2; aim = dir; found = true;
            }
            if (found) fwd = aim;
            var e = f.Create();
            f.Set(e, new NxProjectile
            {
                Team = c->Team,
                Owner = c->Player,
                Pos = c->Pos + fwd + new FPVector3(0, 1, 0), // muncul 1 unit di depan, setinggi dada
                Vel = fwd * m.ProjectileSpeed,
                Life = (ushort)m.ProjectileLife,
                Damage = m.Damage,
                IsSkill = (byte)(m.IsSkill ? 1 : 0),
                Move = m,
            });
        }
    }
}
