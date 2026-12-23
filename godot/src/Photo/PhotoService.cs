using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.Save;

namespace SmokeSpotters.Photo;

/// <summary>
/// Gemeinsames Fotoalbum (GDD Kap. 05). Wer die Fotokamera haelt und durch den Sucher schaut, loest mit <see cref="InputSetup.Use"/> aus:
/// Das eigene Bild ohne HUD wird auf den Sucher zugeschnitten, verkleinert und als JPG an den Host geschickt. Der Host vergibt die Nummer,
/// fuehrt das Album und legt die Bilder zum Spielstand (<c>photos/</c>). Alle kennen die Nummern; die Bilddaten holt sich ein Client erst,
/// wenn ein Bilderrahmen das Foto zeigt (<see cref="Placed.Flag"/> = Nummer). Das Bild in voller Groesse landet zusaetzlich beim
/// Fotografen in <c>user://photos/</c>.
/// </summary>
public partial class PhotoService : Node
{
    public static PhotoService? Current { get; private set; }

    /// <summary>Nummern der Fotos im Album, aelteste zuerst.</summary>
    public IReadOnlyList<int> Album => _album;
    /// <summary>Ein eigenes Foto ist im Album (fuer das Polaroid im HUD).</summary>
    public event Action<Texture2D>? Taken;
    /// <summary>Der Verschluss hat gerade ausgeloest.</summary>
    public event Action? Shutter;

    private readonly List<int> _album = new();
    private readonly Dictionary<int, byte[]> _data = new();
    private readonly Dictionary<int, Texture2D> _textures = new();
    private readonly Dictionary<int, string> _files = new();
    private readonly HashSet<int> _asked = new();
    private readonly Dictionary<long, double> _last = new();
    private InventoryService _inventory = null!;
    private Texture2D? _mine;
    private bool _busy;
    private double _time, _nextShot;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = InventoryService.Current!;
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (Current == this) Current = null;
    }

    private PlayerController? Me => GetNodeOrNull<PlayerController>($"../Players/{Multiplayer.GetUniqueId()}");

    /// <summary>Schaut der lokale Spieler gerade durch den Sucher?</summary>
    public static bool AtViewfinder(PlayerController? me) => me is { AimBlend: >= 0.5f } && PhotoRules.IsCamera(GameData.Db, me.AimTool);

    public override void _UnhandledInput(InputEvent e)
    {
        if (e.IsActionPressed(InputSetup.Use) && Input.MouseMode == Input.MouseModeEnum.Captured && AtViewfinder(Me)) Shoot();
    }

    public override void _Process(double delta)
    {
        _time += delta;
        // Test-Bot: --bot-photo[=n] macht n Fotos, sobald er die Kamera hat.
        if (CmdArgs.Has("bot-photo") && _album.Count < Math.Max(1, (int)CmdArgs.GetFloat("bot-photo", 1f)) && _time >= _nextShot
            && ToolService.Current?.Local.Any(id => PhotoRules.IsCamera(GameData.Db, id)) == true) Shoot();
    }

    // ------------------------------------------------------------------ Ausloesen (lokal)

    private async void Shoot()
    {
        var t = GameData.Tuning;
        if (_busy || _time < _nextShot) return;
        _nextShot = _time + t.F("photo.interval_s");
        _busy = true;
        try
        {
            var size = new Vector2I(t.I("photo.width_px"), t.I("photo.height_px"));
            Image image;
            if (DisplayServer.GetName() == "headless") image = TestCard(size, _album.Count);
            else
            {
                var shown = UI.Hud.Shown;
                UI.Hud.Shown = false;
                await ToSignal(RenderingServer.Singleton, RenderingServer.SignalName.FramePostDraw);
                if (!IsInsideTree()) return;
                image = GetViewport().GetTexture().GetImage();
                UI.Hud.Shown = shown;
                var cut = PhotoRules.Frame(image.GetSize(), t.F("photo.frame_share"), size.X / (float)size.Y);
                image = image.GetRegion(new Rect2I((Vector2I)cut.Position, (Vector2I)cut.Size));
                image.Convert(Image.Format.Rgb8);
                KeepFullSize(image);
                image.Resize(size.X, size.Y, Image.Interpolation.Lanczos);
            }
            Shutter?.Invoke();
            if (Me is { } me) Audio.AudioService.Current?.PlayWorld("shutter", me.EyePosition);
            var jpg = image.SaveJpgToBuffer(t.F("photo.quality"));
            _mine = Picture(image);
            if (NetSession.Instance.IsHost) Accept(Multiplayer.GetUniqueId(), jpg);
            else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.Submit, jpg);
        }
        finally { _busy = false; }
    }

    /// <summary>Das Bild in voller Groesse fuer den Fotografen selbst. Automatisierte Laeufe schreiben nichts.</summary>
    private static void KeepFullSize(Image image)
    {
        if (CmdArgs.Has("quit-after") || CmdArgs.Has("no-save")) return;
        try
        {
            var dir = ProjectSettings.GlobalizePath("user://photos");
            Directory.CreateDirectory(dir);
            File.WriteAllBytes(Path.Combine(dir, $"{DateTime.Now:yyyyMMdd_HHmmss}.jpg"), image.SaveJpgToBuffer(GameData.Tuning.F("photo.quality_full")));
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { GD.PushWarning($"[Foto] Nicht in user://photos abgelegt: {e.Message}"); }
    }

    /// <summary>Headless gibt es kein Bild: ein Verlauf, dessen Farbe von der Nummer abhaengt.</summary>
    private static Image TestCard(Vector2I size, int n)
    {
        var image = Image.CreateEmpty(size.X, size.Y, false, Image.Format.Rgb8);
        for (var y = 0; y < size.Y; y++)
            image.FillRect(new Rect2I(0, y, size.X, 1), Color.FromHsv(n * 0.17f % 1f, 0.5f, 0.3f + 0.6f * y / size.Y));
        return image;
    }

    // ------------------------------------------------------------------ Host

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Submit(byte[] jpg)
    {
        if (NetSession.Instance.IsHost) Accept(Multiplayer.GetRemoteSenderId(), jpg);
    }

    private void Accept(long peer, byte[] jpg)
    {
        var t = GameData.Tuning;
        if (ToolService.Current?.Of(peer).Any(id => PhotoRules.IsCamera(GameData.Db, id)) != true) return;
        if (_last.TryGetValue(peer, out var last) && _time - last < t.F("photo.interval_s") * 0.5f) return;
        _last[peer] = _time;
        if (jpg.Length > t.I("photo.max_kb") * 1024 || Decode(jpg) is not { } image
            || image.GetWidth() != t.I("photo.width_px") || image.GetHeight() != t.I("photo.height_px"))
        {
            GD.PushWarning($"[Foto] Bild von Peer {peer} abgelehnt ({jpg.Length} Bytes)");
            return;
        }
        var hung = Hung().ToHashSet();
        switch (PhotoRules.MakeRoom(_album, hung, t.I("photo.album_max")))
        {
            case -1: _inventory.Tell(peer, "HUD_PHOTO_FULL"); return;
            case { } old: Forget(old); break;
        }
        var id = _album.Count == 0 ? 1 : _album.Max() + 1;
        while (hung.Contains(id)) id++;
        _data[id] = jpg;
        _album.Add(id);
        Share();
        GD.Print($"[Foto] Peer {peer} macht Foto {id} ({jpg.Length / 1024} KB, {_album.Count} im Album)");
        if (peer == Multiplayer.GetUniqueId()) Confirm(id);
        else RpcId(peer, MethodName.Confirm, id);
    }

    private static IEnumerable<int> Hung() =>
        BuildService.Current?.PiecesWith(FurnitureUse.Photo).Select(p => p.Data.Flag).Where(f => f > 0) ?? Enumerable.Empty<int>();

    private void Forget(int id)
    {
        _album.Remove(id);
        _data.Remove(id);
        _textures.Remove(id);
        _files.Remove(id);
    }

    private void OnPlayerJoined(long peer)
    {
        if (NetSession.Instance.IsHost && peer != Multiplayer.GetUniqueId() && _album.Count > 0) RpcId(peer, MethodName.SyncAlbum, _album.ToArray());
    }

    private void Share()
    {
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.SyncAlbum, _album.ToArray());
        RefreshFrames();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SyncAlbum(int[] ids)
    {
        foreach (var gone in _album.Except(ids).ToList()) Forget(gone);
        _album.Clear();
        _album.AddRange(ids);
        RefreshFrames();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Confirm(int id)
    {
        _inventory.ShowLocal(string.Format(Tr("HUD_PHOTO_TAKEN"), _album.Count, GameData.Tuning.I("photo.album_max")));
        if (_mine is not { } mine) return;
        _textures[id] = mine;
        _mine = null;
        Taken?.Invoke(mine);
    }

    // ------------------------------------------------------------------ Bilder

    /// <summary>Textur eines Fotos; null = noch nicht da (ein Client fragt dann einmal beim Host nach) oder unbekannt.</summary>
    public Texture2D? TextureOf(int id)
    {
        if (_textures.TryGetValue(id, out var ready)) return ready;
        if (_data.TryGetValue(id, out var jpg)) return Decode(jpg) is { } image ? _textures[id] = Picture(image) : null;
        if (!NetSession.Instance.IsHost && _album.Contains(id) && _asked.Add(id)) RpcId(MultiplayerPeer.TargetPeerServer, MethodName.Request, id);
        return null;
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Request(int id)
    {
        if (NetSession.Instance.IsHost && _data.TryGetValue(id, out var jpg)) RpcId(Multiplayer.GetRemoteSenderId(), MethodName.Deliver, id, jpg);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Deliver(int id, byte[] jpg)
    {
        _data[id] = jpg;
        GD.Print($"[Foto] Foto {id} vom Host erhalten ({jpg.Length / 1024} KB)");
        RefreshFrames();
    }

    /// <summary>Mit Verkleinerungsstufen, sonst flimmert das Bild im Rahmen aus der Ferne.</summary>
    private static Texture2D Picture(Image image)
    {
        image.GenerateMipmaps();
        return ImageTexture.CreateFromImage(image);
    }

    private static Image? Decode(byte[] jpg)
    {
        // Anfang eines JPG pruefen, sonst meldet Godot einen Fehler statt nur «nein»
        if (jpg.Length < 4 || jpg[0] != 0xFF || jpg[1] != 0xD8) return null;
        var image = new Image();
        return image.LoadJpgFromBuffer(jpg) == Error.Ok && !image.IsEmpty() ? image : null;
    }

    private static void RefreshFrames()
    {
        foreach (var piece in BuildService.Current?.PiecesWith(FurnitureUse.Photo) ?? Enumerable.Empty<BuiltPiece>()) piece.ShowPhoto();
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: Liste fuer den Spielstand; schreibt Bilder, die noch nicht auf der Platte liegen, nach <paramref name="dir"/>.</summary>
    public List<PhotoSave> Snapshot(string dir)
    {
        foreach (var id in _album.Where(id => !_files.ContainsKey(id)))
        {
            Directory.CreateDirectory(dir);
            // Eigener Name je Foto: ein neues Spiel im selben Ordner ueberschreibt keine alten Bilder.
            var name = $"{DateTime.Now:yyyyMMdd_HHmmss}_{id}.jpg";
            File.WriteAllBytes(Path.Combine(dir, name), _data[id]);
            _files[id] = name;
        }
        return _album.Select(id => new PhotoSave { Id = id, File = _files[id] }).ToList();
    }

    /// <summary>Host: Album aus dem Spielstand. Fehlt eine Datei, fehlt nur dieses Foto (der Rahmen zeigt dann den alten Abzug).</summary>
    public void Restore(IEnumerable<PhotoSave> photos, string dir)
    {
        foreach (var photo in photos.Take(GameData.Tuning.I("photo.album_max")))
        {
            var path = Path.Combine(dir, Path.GetFileName(photo.File));
            try
            {
                if (photo.Id <= 0 || _album.Contains(photo.Id) || !File.Exists(path)) continue;
                _data[photo.Id] = File.ReadAllBytes(path);
            }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException) { continue; }
            _files[photo.Id] = Path.GetFileName(photo.File);
            _album.Add(photo.Id);
        }
        if (_album.Count == 0) return;
        GD.Print($"[Foto] {_album.Count} Fotos im Album geladen");
        Share();
    }

    /// <summary>Fuer NETSTATE: Fotos im Album / davon gerade in einem Rahmen zu sehen.</summary>
    public string Describe() =>
        $"{_album.Count}/{BuildService.Current?.PiecesWith(FurnitureUse.Photo).Count(p => p.PhotoVisible) ?? 0}";
}
