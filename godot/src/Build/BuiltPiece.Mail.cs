using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Reine Regeln der Post (GDD Kap. 05; <c>world.json</c> → <c>letters</c>, <c>tuning.json</c> → <c>mail</c>), im Selbsttest geprueft.</summary>
public static class MailRules
{
    /// <summary>So viele Briefe sind bis zum Tag <paramref name="day"/> gekommen: der erste am ersten Tag, dann alle <paramref name="everyDays"/> Tage einer.</summary>
    public static int Arrived(int day, int everyDays, int total) => Mathf.Clamp(1 + (day - 1) / Mathf.Max(1, everyDays), 0, total);

    public static string TextKey(string id) => $"LETTER_{id.ToUpperInvariant()}";
    public static string FromKey(string id) => $"LETTER_FROM_{id.ToUpperInvariant()}";
}

/// <summary>
/// Briefkasten: <see cref="Placed.Flag"/> = so viele Briefe sind gelesen. Liegt Post darin, steht das rote Faehnchen und die Umschlaege
/// schauen heraus. <c>E</c> oeffnet den naechsten Brief; ist alles gelesen, blaettert es durch die alten.
/// </summary>
public partial class BuiltPiece
{
    private Node3D? _mailFlag, _mailLetters;
    private Tween? _mailTween;
    private int _mailShown = -1, _mailOld = -1;

    /// <summary>Ungelesene Briefe im Kasten.</summary>
    public int MailNow => Mathf.Max(0, MailArrived - Data.Flag);
    private static int MailArrived => MailRules.Arrived(TimeService.Instance.Day, GameData.Tuning.I("mail.every_days"), GameData.Db.World.Letters.Count);

    private string MailPrompt() => $"{Tr(_nameKey)}: {MailNow switch { 0 => Tr("MAIL_OLD"), 1 => Tr("MAIL_OPEN_ONE"), var n => string.Format(Tr("MAIL_OPEN"), n) }}";

    private void ReadMail()
    {
        if (MailNow > 0)
        {
            _owner.RequestUse(Data.Uid);
            return;
        }
        if (Data.Flag <= 0) return;
        _mailOld = Mathf.PosMod(_mailOld < 0 ? Data.Flag - 1 : _mailOld - 1, Data.Flag); // vom neuesten zum aeltesten
        _owner.ShowLetter(Data.Uid, _mailOld);
    }

    private void AddMail()
    {
        var t = GameData.Tuning;
        _mailFlag = Hang("mail.flag_model", "mail.flag_m");
        _mailLetters = Hang("mail.letters_model", "mail.letters_m");
        UpdateMail();

        Node3D? Hang(string model, string at)
        {
            if (!ModelLib.Exists(t.S(model))) return null;
            var node = Res.Load<PackedScene>(ModelLib.Path(t.S(model))).Instantiate<Node3D>();
            var m = t.FArr(at);
            node.Position = new Vector3(m[0], m[1], m[2]);
            AddChild(node);
            return node;
        }
    }

    private void UpdateMail()
    {
        if (Function != FurnitureUse.Mail || _mailFlag is null || _mailShown == MailNow) return;
        var first = _mailShown < 0;
        _mailShown = MailNow;
        if (_mailLetters is not null) _mailLetters.Visible = MailNow > 0;
        var angle = Mathf.DegToRad(MailNow > 0 ? 0f : GameData.Tuning.F("mail.flag_down_deg"));
        _mailTween?.Kill();
        if (first || !IsInsideTree())
        {
            _mailFlag.Rotation = new Vector3(angle, 0f, 0f);
            return;
        }
        _mailTween = CreateTween().SetTrans(Tween.TransitionType.Back).SetEase(Tween.EaseType.Out);
        _mailTween.TweenProperty(_mailFlag, "rotation:x", angle, GameData.Tuning.F("mail.flag_s"));
    }
}
