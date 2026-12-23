using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest der Post (<see cref="MailRules"/>, <c>world.json</c> → <c>letters</c>).</summary>
public partial class SelfTest
{
    private void TestMail()
    {
        var (db, t) = (GameData.Db, GameData.Tuning);
        foreach (var path in new[] { "mail.every_days", "mail.flag_down_deg", "mail.flag_s", "mail.width_px", "mail.height_px", "mail.top_px", "mail.pad_px", "mail.font_px", "mail.open_s", "mail.tilt_deg", "mail.read_m" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' positiv");
        Check(t.F("mail.read_m") > t.F("interact.range_m"), "Post: Brief bleibt in Reichweite des Kastens offen");
        Check(ResourceLoader.Exists(t.S("mail.font")) && t.FArr("mail.paper_color").Length >= 3 && t.FArr("mail.ink_color").Length >= 3, "Post: Schrift und Farben");
        foreach (var part in new[] { "flag", "letters" }) Check(ModelLib.Exists(t.S($"mail.{part}_model")) && t.FArr($"mail.{part}_m").Length == 3, $"Post: Teil {part}");
        var letters = db.World.Letters;
        Check(letters.Count >= 8 && letters.Distinct().Count() == letters.Count, "Post: Briefe eindeutig");
        foreach (var key in letters.SelectMany(l => new[] { MailRules.TextKey(l), MailRules.FromKey(l) }).Concat(new[] { "MAIL_OPEN", "MAIL_OPEN_ONE", "MAIL_OLD", "MAIL_PAGE" })) Check(Tr(key) != key, $"Text {key} vorhanden");
        Check(MailRules.Arrived(1, 2, 12) == 1 && MailRules.Arrived(2, 2, 12) == 1 && MailRules.Arrived(3, 2, 12) == 2 && MailRules.Arrived(99, 2, 12) == 12, "Post: alle zwei Tage ein Brief, bis alle da sind");
        Check(db.FurnitureById.Values.Count(f => FurnitureRules.UseOf(t, f) == FurnitureUse.Mail) == 1 && FurnitureRules.Interactive(FurnitureUse.Mail), "Briefkasten laesst sich oeffnen");
    }
}
