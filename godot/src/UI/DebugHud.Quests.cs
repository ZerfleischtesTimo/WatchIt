using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer die Auftraege (<see cref="QuestService"/>): die schmale Zeile unter dem Status oben rechts mit dem
/// aktiven Auftrag («Saege 4 Bretter  1/4»). Nach einem Abschluss zeigt die Zeile <c>quests.done_notice_s</c> lang den
/// erledigten Auftrag mit der Belohnung (Haken statt Raute), dann den naechsten.
/// </summary>
public partial class DebugHud
{
    /// <summary>Im HUD steht nur der Auftrag selbst, das Wort «Auftrag» ersetzt das Zeichen davor.</summary>
    private const string QuestFormat = "{0}", QuestCountFormat = "{0}  {1}/{2}";

    private float _questDoneLeft;

    private void SetupQuests()
    {
        if (QuestService.Current is not { } quests) return;
        quests.Changed += RefreshQuestLine;
        quests.Completed += ShowQuestDone;
        if (Build.BuildService.Current is { } build) build.RoomsChanged += RefreshQuestLine;
        TreeExiting += () =>
        {
            quests.Changed -= RefreshQuestLine;
            quests.Completed -= ShowQuestDone;
            if (Build.BuildService.Current is { } gone) gone.RoomsChanged -= RefreshQuestLine;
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
            ? QuestLine(QuestFormat, QuestCountFormat, Tr(QuestRules.LabelKey(quest)), quests.Progress, quest.Goal.Count) + HouseLine(quest)
            : "";
        _questGlyph.SetKind(HudGlyph.Kind.Task, HudTheme.Accent);
        RefreshStatus();
        RefreshActiveTab();
    }

    /// <summary>Beim Auftrag «rooms» zweite Zeile mit dem Stand des angefangenen Hauses: «Wände 4/5 · Dach 0/2».</summary>
    public static string HouseLine(QuestStepDef quest) =>
        quest.Goal.Type == QuestRules.Rooms && Build.BuildService.Current?.HouseProgress is { } house
            ? "\n" + string.Format(Hud.T("HUD_QUEST_HOUSE"), house.Walls, house.WallsNeeded, house.Covered, house.CoverNeeded)
            : "";

    /// <summary>«Glas ×2, Farbe ×3» aus dem Lohn eines Auftrags.</summary>
    public static string RewardItems(QuestStepDef quest) =>
        string.Join(", ", quest.Reward.Items.Select(kv => $"{HudIcons.NameOf(GameData.Db, kv.Key)} ×{kv.Value}"));

    private void ShowQuestDone(QuestStepDef quest)
    {
        // Auftraege ohne Belohnung (Orte der Einfuehrung) zeigen nur «Erledigt: …».
        _quest.Text = quest.Reward.Trust == 0 && quest.Reward.Credits == 0
            ? string.Format(Tr("HUD_QUEST_DONE_PLAIN"), Tr(QuestRules.LabelKey(quest)))
            : string.Format(Tr("HUD_QUEST_DONE"), Tr(QuestRules.LabelKey(quest)), quest.Reward.Trust, quest.Reward.Credits);
        if (quest.Reward.Items.Count > 0) _quest.Text += "\n" + string.Format(Tr("HUD_QUEST_GOODS"), RewardItems(quest));
        _questDoneLeft = GameData.Db.QuestLine.DoneNoticeS;
        _questGlyph.SetKind(HudGlyph.Kind.Check, HudTheme.Accent);
        RefreshStatus();
    }

    private void RefreshQuests(double delta)
    {
        if (_questDoneLeft <= 0f) return;
        _questDoneLeft -= (float)delta;
        if (_questDoneLeft <= 0f) RefreshQuestLine();
    }
}
