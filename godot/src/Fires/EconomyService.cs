using System;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Fires;

/// <summary>Vertrauen, Gutschriften und Rang der Gruppe (GDD Kap. 04). Der Host rechnet, alle bekommen den Stand.</summary>
public partial class EconomyService : Node
{
    public int Trust { get; private set; }
    public int Credits { get; private set; }
    public RankDef Rank => RankFor(GameData.Db, Trust, _bestRank);

    public event Action? Changed;

    private int _bestRank;

    public override void _Ready()
    {
        Credits = GameData.Tuning.I("economy.credits_start");
        // Test: --credits=200 startet mit so vielen Gutschriften.
        if (OS.IsDebugBuild() && CmdArgs.Has("credits")) Credits = (int)CmdArgs.GetFloat("credits", Credits);
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
    }

    public override void _ExitTree() => NetSession.Instance.PlayerJoined -= OnPlayerJoined;

    /// <summary>Hoechster Rang, dessen Schwelle erreicht ist. Der Rang sinkt nie (guardrails.rank_never_drops).</summary>
    public static RankDef RankFor(GameDb db, int trust, int bestRank = 0)
    {
        var byTrust = db.Progression.Ranks.Where(r => trust >= r.TrustMin).MaxBy(r => r.Rank) ?? db.Progression.Ranks[0];
        return byTrust.Rank >= bestRank ? byTrust : db.Progression.Ranks.First(r => r.Rank == bestRank);
    }

    /// <summary>Host: Vertrauen und Gutschriften aendern (Vertrauen faellt nie unter penalties.guardrails.min_trust).</summary>
    public void Add(int trust, int credits)
    {
        if (!NetSession.Instance.IsHost) return;
        Set(Math.Max(GameData.Tuning.I("penalties.guardrails.min_trust"), Trust + trust), Math.Max(0, Credits + credits), _bestRank);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Set, Trust, Credits, _bestRank);
    }

    /// <summary>Host: Gutschriften ausgeben (Bestellung). Falsch, wenn es nicht reicht; dann wird nichts abgezogen.</summary>
    public bool TrySpend(int credits)
    {
        if (!NetSession.Instance.IsHost || credits < 0 || Credits < credits) return false;
        Add(0, -credits);
        return true;
    }

    public int BestRank => _bestRank;

    /// <summary>Host: Stand aus einem Spielstand uebernehmen.</summary>
    public void Restore(int trust, int credits, int bestRank)
    {
        if (!NetSession.Instance.IsHost) return;
        Set(trust, credits, bestRank);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Set, Trust, Credits, _bestRank);
    }

    private void OnPlayerJoined(long peer)
    {
        if (NetSession.Instance.IsHost && peer != Multiplayer.GetUniqueId()) RpcId(peer, MethodName.Set, Trust, Credits, _bestRank);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Set(int trust, int credits, int bestRank)
    {
        Trust = trust;
        Credits = credits;
        _bestRank = Math.Max(bestRank, RankFor(GameData.Db, trust, bestRank).Rank);
        Changed?.Invoke();
    }

    public string Describe() => $"{Trust}/{Credits}/{Rank.Id}";
}
