using System;
using Photon.Deterministic;

namespace Quantum
{
    /// <summary>Satu hero: identitas + move J/K + parameter bot. Dibuat baker dari combat_moves.json.</summary>
    public partial class NxHeroConfig : AssetObject
    {
        public byte HeroId;           // = heroId katalog backend
        public string DisplayName;
        public string Archetype;
        public string Tagline;
        public string PortraitKey;    // Resources/<key> (View)
        public string[] ControlHints = Array.Empty<string>();
        public AssetRef<NxMoveAsset> Attack;   // J
        public AssetRef<NxMoveAsset> Skill;    // K
        public NxAiStyle AiStyle;
        public FP AiRetreatRange2;    // 0 = tidak pernah mundur
        public FP AiAdvanceRange2;    // maju bila jarak^2 di atas ini
        public FP AiAttackRange2;     // 0 = tanpa batas jarak
        public int AiAttackInterval;  // tick AiTimer minimum antar serangan
    }
}
