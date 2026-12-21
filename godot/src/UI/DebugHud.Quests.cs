using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer die Auftraege (<see cref="QuestService"/>): eine Zeile unter der Uhr mit dem aktiven Auftrag
/// («Auftrag: Saege 4 Bretter (1/4)»). Nach einem Abschluss zeigt die Zeile <c>quests.done_notice_s</c> lang den
/// erledigten Auftrag mit der Belohnung, dann den naechsten.
/// </summary>
public partial class DebugHud
{
    /// <summary>Abstand der Zeile vom oberen Rand: direkt unter der Uhr.</summary>
    private const int QuestTopPx = 64;
    /// <summary>Die Schlafzeile rueckt darunter, damit sich die beiden nicht ueberdecken.</summary>
    private const int SleepTopPx = 90;

    private Label _quest = null!;
    private float _questDoneLeft;

    private void SetupQuests(Control root)
    {
        _quest = Text(root, 16);
        _quest.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterTop, Control.LayoutPresetMode.Minsize);
        _quest.GrowHorizontal = Control.GrowDirection.Both;
        _quest.OffsetTop = QuestTopPx;
        _sleep.OffsetTop = SleepTopPx;

        if (QuestService.Current is not { } quests) return;
        quests.Changed += RefreshQuestLine;
        quests.Completed += ShowQuestDone;
        TreeExiting += () =>
        {
            quests.Changed -= RefreshQuestLine;
            quests.Completed -= ShowQuestDone;
        };
        RefreshQuestLine();
    }

    /// <summary>Text der Zeile fuer einen Auftrag; Zaehlziele mit Fortschritt in Klammern.</summary>
    public static string QuestLine(string format, string formatCount, string label, int progress, int count) =>
        count > 1 ? string.Format(formatCount, label, progress, count) : string.Format(format, label);

    private void RefreshQuestLine()
    {
        if (_questDoneLeft > 0f) return; // die Abschluss-Meldung bleibt stehen, bis ihre Zeit um ist
        var quests = QuestService.Current;
        _quest.Text = quests?.Active is { } quest
            ? QuestLine(Tr("HUD_QUEST"), Tr("HUD_QUEST_COUNT"), Tr(QuestRules.LabelKey(quest)), quests.Progress, quest.Goal.Count)
            : "";
    }

    private void ShowQuestDone(QuestStepDef quest)
    {
        _quest.Text = string.Format(Tr("HUD_QUEST_DONE"), Tr(QuestRules.LabelKey(quest)), quest.Reward.Trust, quest.Reward.Credits);
        _questDoneLeft = GameData.Db.QuestLine.DoneNoticeS;
    }

    private void RefreshQuests(double delta)
    {
        if (_questDoneLeft <= 0f) return;
        _questDoneLeft -= (float)delta;
        if (_questDoneLeft <= 0f) RefreshQuestLine();
    }
}
