using System;
using Photon.Deterministic;

namespace Quantum
{
    /// <summary>Jenis eksekusi move. Melee = ayunan sphere di depan; Projectile = peluru lurus; Lunge = dash + ayunan.</summary>
    public enum NxMoveKind : byte { Melee = 0, Projectile = 1, Lunge = 2 }

    /// <summary>Gaya bot. Angka jarak/interval ada di <see cref="NxHeroConfig"/>.</summary>
    public enum NxAiStyle : byte { Melee = 0, Zoner = 1 }

    /// <summary>
    /// Event View berbasis offset tick dari awal move (tick 0 = tick move dimulai).
    /// HANYA untuk Unity View (trail/sfx/vfx/hitstop/expression/camera_shake); simulasi tidak membacanya.
    /// </summary>
    [Serializable]
    public struct NxMoveEvent
    {
        public int Tick;
        public string Type;
        public string Param;
    }

    /// <summary>
    /// Satu move (J/K/gear-skill). Dibuat oleh baker (Nexus ▸ Bake Combat Moves) dari combat_moves.json —
    /// jangan edit manual. Semua angka tick 60 Hz dan FP; tanpa float.
    /// </summary>
    public partial class NxMoveAsset : AssetObject
    {
        public string MoveId;
        public NxMoveKind Kind;
        public int StartupTicks;      // tick sebelum aktif (0 = langsung)
        public int ActiveTicks;       // jendela hitbox (melee/lunge)
        public int RecoveryTicks;     // terkunci setelah aktif berakhir (habis/kontak)
        public int CooldownTicks;     // dipasang ke AttackCd (slot 0) / SkillCd (slot 1)
        public bool GroundOnly;
        public bool AllowedInCritical = true;
        public bool IsSkill;          // statistik skillsHit
        public FP Damage;
        public FP Knockback;
        public FP LaunchUp;
        public int HitStunTicks;
        public int HitPauseTicks;     // hitpause penyerang saat kontak (melee)
        public FP Range;              // melee/lunge: jarak pusat = radius; projectile: radius kontak
        public FP ProjectileSpeed;
        public int ProjectileLife;
        public int DashTicks;         // lunge
        public int InvulnTicks;       // lunge
        public NxMoveEvent[] Events = Array.Empty<NxMoveEvent>();
    }
}
