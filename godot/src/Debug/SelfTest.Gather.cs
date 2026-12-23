using System.Linq;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Sammeln (<see cref="ResourceNodes"/>): aufheben mit einem Tastendruck, schlagen mit Werkzeug, Tuning, Texte.</summary>
public partial class SelfTest
{
    private void TestGather()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "interact.hit_cooldown_s", "interact.hit_host_tolerance", "interact.hit_squash", "interact.hit_anim_s", "interact.assist_deg", "interact.assist_max_reach_m", "interact.assist_range_m", "interact.assist_block_slack_m" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.F("interact.hit_host_tolerance") <= 1f, "Der Host verlangt hoechstens die volle Abklingzeit");
        Check(t.F("interact.hit_squash") < 0.5f && t.F("interact.hit_anim_s") <= t.F("interact.hit_cooldown_s"), "Das Wackeln ist klein und vor dem naechsten Schlag vorbei");
        Check(t.F("interact.assist_range_m") <= t.F("interact.range_m") + t.F("interact.host_range_slack_m"), "Die Zielhilfe reicht nicht weiter, als der Host annimmt");
        foreach (var key in new[] { "NODE_HIT", "NODE_HIT_PROGRESS" }) Check(Tr(key) != key, $"Text {key} vorhanden");

        // Daten: ohne Werkzeug ein Tastendruck, kein Balken; mit Schlaegen keine Haltedauer; Halten nur an der Angelstelle
        var nodes = db.World.ResourceNodes;
        Check(nodes.All(d => d.Hits >= 1 && d.TimeS >= 0f), "Jede Sammelstelle hat mindestens einen Schlag und keine negative Zeit");
        Check(nodes.Where(d => d.Tool is null).All(d => d.TimeS == 0f && d.Hits == 1), "Stellen ohne Werkzeug sammelt man mit einem Tastendruck");
        Check(nodes.Where(d => d.Hits > 1).All(d => d.Tool is not null && d.TimeS == 0f), "Geschlagen wird nur mit Werkzeug und ohne Haltedauer");
        foreach (var id in new[] { "fallen_tree", "boulder" })
            Check(nodes.Any(d => d.Id == id && d.Hits > 1), $"'{id}' wird geschlagen");
        Check(nodes.Any(d => d.Id == "fishing_spot" && d.Hits == 1 && d.TimeS > 0f), "An der Angelstelle haelt man die Taste");
        Check(nodes.Where(d => d.Hits > 1).All(d => d.Yield[0] >= d.Hits), "Jeder Schlag gibt etwas: nie mehr Schlaege als der kleinste Ertrag");

        // Regeln: Ertrag verteilt sich restlos, besseres Werkzeug braucht weniger Schlaege, Abklingzeit mit Toleranz
        foreach (var (amount, hits) in new[] { (7, 4), (3, 4), (8, 3), (1, 1), (0, 4) })
        {
            var shares = Enumerable.Range(1, hits).Select(h => ResourceNodes.HitShare(amount, hits, h)).ToList();
            Check(shares.Sum() == amount && shares.All(s => s >= 0) && shares.Max() - shares.Min() <= 1, $"{amount} Ertrag verteilt sich gleichmaessig auf {hits} Schlaege");
        }
        Check(ResourceNodes.HitShare(3, 4, 4) > 0, "Der letzte Schlag gibt etwas, auch wenn der Ertrag kleiner ist als die Schlagzahl");
        var tree = nodes.First(d => d.Id == "fallen_tree");
        var (axe, saw) = (ToolService.GatherMult(db, "axe", tree.Material), ToolService.GatherMult(db, "saw_bow", tree.Material));
        Check(ResourceNodes.HitsFor(tree, axe) == tree.Hits, "Mit der Axt braucht der Baum die Schlaege aus den Daten");
        Check(ResourceNodes.HitsFor(tree, saw) is var fewer && fewer >= 1 && fewer < tree.Hits, "Mit der Buegelsaege braucht der Baum weniger Schlaege");
        Check(nodes.Where(d => d.Hits == 1).All(d => ResourceNodes.HitsFor(d, 1f) == 1 && ResourceNodes.HitsFor(d, 2f) == 1), "Ein Schlag bleibt ein Schlag");
        var cooldownMs = (ulong)(t.F("interact.hit_cooldown_s") * 1000f);
        Check(ResourceNodes.HitAllowed(t, 5000 + cooldownMs, 5000) && !ResourceNodes.HitAllowed(t, 5000 + cooldownMs / 4, 5000), "Der Host nimmt Schlaege im Takt an und zu schnelle nicht");
    }
}
