using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Photo;
using SmokeSpotters.Save;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer Fotokamera, Album und Bilderrahmen (<see cref="PhotoRules"/>, <c>tuning.json</c> → <c>photo</c>).</summary>
public partial class SelfTest
{
    private void TestPhoto()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "photo.width_px", "photo.height_px", "photo.quality", "photo.quality_full", "photo.max_kb", "photo.album_max", "photo.interval_s",
                     "photo.zoom_step_deg", "photo.frame_share", "photo.corner_len", "photo.corner_px", "photo.shutter_s", "photo.polaroid_px", "photo.polaroid_s", "photo.paper_roughness" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' positiv");
        Check(t.FArr("photo.shade_color").Length == 4 && t.FArr("photo.line_color").Length == 4 && t.FArr("photo.paper_color").Length == 3, "Farben von Sucher und Polaroid vollstaendig");
        var fov = t.FArr("photo.fov_deg");
        Check(fov.Length == 2 && fov[0] > 1f && fov[0] < fov[1] && fov[1] < 120f, "Zoom der Kamera: nah enger als weit");
        Check(Mathf.IsEqualApprox(PhotoRules.Zoom(t, fov[1], 1), fov[1] - t.F("photo.zoom_step_deg")) && Mathf.IsEqualApprox(PhotoRules.Zoom(t, fov[0], 9), fov[0]) && Mathf.IsEqualApprox(PhotoRules.Zoom(t, fov[1], -9), fov[1]),
            "Zoom bleibt in den Grenzen");
        Check(PhotoRules.IsCamera(db, "camera_photo") && ToolService.IsHandheld(db, "camera_photo") && !PhotoRules.IsCamera(db, "flashlight") && !PhotoRules.IsCamera(db, "") && !PhotoRules.IsCamera(db, ToolService.Hands), "Nur die Fotokamera fotografiert");

        Check(t.Count("photo.old") > 0 && Enumerable.Range(0, t.Count("photo.old")).All(i => ResourceLoader.Exists(t.S($"photo.old.{i}"))), "Alte Abzuege fuer leere Rahmen vorhanden");
        // Blaettern im Rahmen: neuestes zuerst, nach dem aeltesten wieder der alte Abzug
        var album = new List<int> { 3, 5, 8 };
        Check(PhotoRules.Next(0, album) == 8 && PhotoRules.Next(8, album) == 5 && PhotoRules.Next(5, album) == 3 && PhotoRules.Next(3, album) == 0, "Rahmen blaettert durch das Album");
        Check(PhotoRules.Next(4, album) == 8 && PhotoRules.Next(4, new List<int>()) == 0, "Verschwundenes Foto: weiter mit dem neuesten, ohne Fotos der alte Abzug");
        Check(PhotoRules.MakeRoom(album, new HashSet<int>(), 4) is null && PhotoRules.MakeRoom(album, new HashSet<int> { 3 }, 3) == 5 && PhotoRules.MakeRoom(album, new HashSet<int> { 3, 5, 8 }, 3) == -1, "Volles Album: das aelteste, das nirgends haengt, macht Platz");

        var aspect = t.I("photo.width_px") / (float)t.I("photo.height_px");
        foreach (var screen in new[] { new Vector2(1920, 1080), new Vector2(1280, 1024), new Vector2(3440, 1440), new Vector2(800, 1200) })
        {
            var cut = PhotoRules.Frame(screen, t.F("photo.frame_share"), aspect);
            Check(cut.Position.X >= 0f && cut.Position.Y >= 0f && cut.End.X <= screen.X && cut.End.Y <= screen.Y && Mathf.Abs(cut.Size.X / cut.Size.Y - aspect) < 0.01f, $"Sucher passt in {screen.X}x{screen.Y}");
        }

        var frames = db.FurnitureById.Values.Where(f => f.Function == FurnitureRules.FunctionPhoto).ToList();
        Check(frames.Count >= 2, "Mindestens zwei Bilderrahmen");
        foreach (var f in frames)
        {
            Check(FurnitureRules.UseOf(t, f) == FurnitureUse.Photo && FurnitureRules.Interactive(FurnitureUse.Photo) && f.WallMounted, $"'{f.Id}' haengt an der Wand und laesst sich bedienen");
            Check(f.PhotoM is { Length: 6 } m && Mathf.Abs(m[3] / m[4] - aspect) < 0.02f && m[3] < f.Footprint[0], $"'{f.Id}': Bildflaeche im Seitenverhaeltnis der Fotos");
        }
        foreach (var key in new[] { "PHOTO_NEXT", "PHOTO_OFF", "PHOTO_NONE", "HUD_PHOTO_NONE", "HUD_PHOTO_TAKEN", "HUD_PHOTO_FULL", "HUD_CAMERA_HINT", "HUD_CAMERA_SHOOT" }) Check(Tr(key) != key, $"Text {key} vorhanden");

        var back = SaveService.RoundTrip(new SaveData { Photos = { new PhotoSave { Id = 7, File = "a_7.jpg" } } });
        Check(back is { Photos: [{ Id: 7, File: "a_7.jpg" }] }, "Album uebersteht Speichern und Laden");
    }
}
