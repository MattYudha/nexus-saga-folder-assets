using System;
using Photon.Deterministic;

namespace Quantum
{
    /// <summary>Daftar hero yang bisa dimainkan. Urutan = urutan default deck/bot. Dirujuk RuntimeConfig.NexusRoster.</summary>
    public partial class NxRoster : AssetObject
    {
        public AssetRef<NxHeroConfig>[] Heroes = Array.Empty<AssetRef<NxHeroConfig>>();
    }

    public partial class RuntimeConfig
    {
        /// <summary>Roster hero Nexus (data-driven). Diisi View (NexusRosterRef.Ensure) bila kosong.</summary>
        public AssetRef<NxRoster> NexusRoster;
    }
}
