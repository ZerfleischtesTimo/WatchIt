using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.Audio;

/// <summary>
/// Klaenge des Bausystems und der Werkzeuge (<c>audio.build</c>): Setzen je nach Material, Abbauen, Tueren, Glocke, Axt, Spitzhacke, fallender Baum. Sie kommen vom Bauteil her,
/// also hoert man auch, wo die anderen gerade bauen. Ausgeloest von <see cref="BuildService.Acted"/>.
/// </summary>
public partial class AudioService
{
    private readonly Dictionary<string, AudioStream[]> _buildSounds = new();
    private AudioStreamPlayer3D[] _buildVoices = System.Array.Empty<AudioStreamPlayer3D>();
    private AudioStreamPlayer3D? _bell;
    private BuildService? _build;
    private int _nextVoice;

    /// <summary>Klanggruppen in <c>audio.build.sounds</c>.</summary>
    public static readonly string[] BuildGroups = { "wood", "stone", "metal", "remove", "door", "chop", "pick", "crack", "thud", "paint", "cluck", "shutter", "purr", "meow", "curio", "chime" };

    /// <summary>Klanggruppe fuers Setzen: das erste Material der Kosten entscheidet (<c>audio.build.material</c>), sonst Holz.</summary>
    public static string BuildGroup(Tuning t, IReadOnlyDictionary<string, int> cost) =>
        cost.Keys.FirstOrDefault() is { } first && t.Has($"audio.build.material.{first}") ? t.S($"audio.build.material.{first}") : "wood";

    /// <summary>Klaenge, die erst beim Auftreffen kommen (kein SceneTreeTimer: der hielte beim Beenden Ressourcen fest).</summary>
    private readonly List<(float Left, string Group, Vector3 At)> _waiting = new();

    private void PlayWaiting(float dt)
    {
        for (var i = _waiting.Count - 1; i >= 0; i--)
        {
            var (left, group, at) = _waiting[i];
            if (left > dt) _waiting[i] = (left - dt, group, at);
            else
            {
                _waiting.RemoveAt(i);
                PlayWorld(group, at);
            }
        }
    }

    private void SetupBuild()
    {
        var t = GameData.Tuning;
        var bus = t.S("audio.sources.bus");
        foreach (var group in BuildGroups)
            _buildSounds[group] = Enumerable.Range(0, t.Count($"audio.build.sounds.{group}"))
                .Select(i => Load(t.S($"audio.build.sounds.{group}.{i}"), loop: false)).OfType<AudioStream>().ToArray();
        _buildVoices = Enumerable.Range(0, t.I("audio.build.voices")).Select(i =>
        {
            var player = new AudioStreamPlayer3D
            {
                Name = $"Build{i}", Bus = bus, AttenuationModel = AudioStreamPlayer3D.AttenuationModelEnum.InverseDistance,
                UnitSize = t.F("audio.build.unit_size_m"), MaxDistance = t.F("audio.build.max_distance_m"),
            };
            AddChild(player);
            return player;
        }).ToArray();
        _bell = Source("Bell", "audio.sources.bell", bus, loop: false);
        _bell.VolumeDb = t.F("audio.sources.bell.volume_db");
    }

    private void HookBuild()
    {
        _build = BuildService.Current;
        if (_build is null) return;
        _build.Acted += OnBuildActed;
        _build.BellRung += OnBell;
    }

    private void UnhookBuild()
    {
        if (Current == this) Current = null;
        if (_build is null) return;
        _build.Acted -= OnBuildActed;
        _build.BellRung -= OnBell;
    }

    private void OnBell(Vector3 at)
    {
        if (_bell is null) return;
        _bell.Position = at;
        _bell.Play();
    }

    private void OnBuildActed(BuildAct act, string id, Vector3 at)
    {
        var group = act switch
        {
            BuildAct.Removed => "remove",
            BuildAct.Moved => "door",
            BuildAct.Painted => "paint",
            _ => BuildGroup(GameData.Tuning, GameData.Db.PartById.TryGetValue(id, out var part) ? part.Cost : GameData.Db.FurnitureById[id].Cost),
        };
        PlayWorld(group, at);
    }

    /// <summary>Kurzer Klang einer Gruppe an einem Ort der Welt, auf Wunsch erst nach <paramref name="delay"/> Sekunden (Schlag der Axt).</summary>
    public void PlayWorld(string group, Vector3 at, float delay = 0f)
    {
        if (_buildVoices.Length == 0 || !IsProcessing()) return; // ohne Tonausgabe steht der Dienst (siehe _Ready)
        if (delay > 0f)
        {
            _waiting.Add((delay, group, at));
            return;
        }
        var t = GameData.Tuning;
        if (!_buildSounds.TryGetValue(group, out var streams) || streams.Length == 0) return;
        var voice = _buildVoices[_nextVoice++ % _buildVoices.Length];
        voice.Stream = streams[_rng.RandiRange(0, streams.Length - 1)];
        voice.Position = at;
        voice.VolumeDb = t.F("audio.build.volume_db") + t.F($"audio.build.gain_db.{group}");
        var jitter = t.F("audio.build.pitch_jitter");
        voice.PitchScale = 1f + _rng.RandfRange(-jitter, jitter);
        voice.Play();
    }
}
