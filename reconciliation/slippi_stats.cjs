// Stats for one list of replays from Slippi's own library (slippi-js, the library behind
// Slippi Launcher's stats). Called by compare.py:  node slippi_stats.cjs input.json output.json
const fs = require('fs');
const { SlippiGame } = require('@slippi/slippi-js/node');
const [input, output] = process.argv.slice(2);
const { files, me } = JSON.parse(fs.readFileSync(input));
const rows = [];
for (const path of files) {
  const game = new SlippiGame(path);
  const stats = game.getStats();
  const winners = game.getWinners().map((w) => w.playerIndex);
  for (const player of game.getSettings().players) {
    const i = player.playerIndex;
    const o = stats.overall.find((x) => x.playerIndex === i);
    const a = stats.actionCounts.find((x) => x.playerIndex === i);
    const t = a.groundTechCount;
    rows.push({
      path, is_me: me.includes((player.connectCode || '').normalize('NFKC').toUpperCase()),
      won: winners.includes(i) ? 1 : 0, kills: o.killCount, damage_dealt: o.totalDamage,
      openings: o.conversionCount, neutral_wins: o.neutralWinRatio.count, counter_hits: o.counterHitRatio.count,
      l_cancel_success: a.lCancelCount.success, l_cancel_fail: a.lCancelCount.fail,
      wavedashes: a.wavedashCount, wavelands: a.wavelandCount, rolls: a.rollCount,
      spotdodges: a.spotDodgeCount, ledge_grabs: a.ledgegrabCount,
      grabs_landed: a.grabCount.success, grab_attempts: a.grabCount.success + a.grabCount.fail,
      missed_techs: t.fail, ground_techs: Object.entries(t).reduce((s, [k, v]) => s + (k === 'fail' ? 0 : v), 0),
    });
  }
}
fs.writeFileSync(output, JSON.stringify(rows));
