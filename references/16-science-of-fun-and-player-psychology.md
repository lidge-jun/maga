# Reference 16 — Science of Fun and Player Psychology

> Korean mirror: [16-science-of-fun-and-player-psychology.ko.md](./16-science-of-fun-and-player-psychology.ko.md)
>
> **Purpose.** Use research to choose better experiments. No paper here can prove that your game is fun.

**Evidence labels**
- **[Opened]** means the paper, slides, article or transcript was read.
- **[Abstract]** means only the abstract or index record was read.
- **[Default]** means a MAGA starting value. No source states it, and it needs playtesting.

Run `maga recipe fun-loop` for a short version. Build the toy with [Reference 13](./13-viral-fun-and-idea-to-playable.md).

---

## 1. Common claims and what the evidence supports

| Common claim | What the evidence says | Use this instead |
|---|---|---|
| "Medium difficulty is always best" | In Lomas's large experiments, easier versions usually held players longer. Moderate difficulty worked best when players chose it | Make Stage 1 easy, then offer stage choice |
| "Near-misses always make people retry" | Contested. Some studies support an effect and others find none | Show honest distance, then measure |
| "People remember unfinished tasks better" | A 2025 meta-analysis found no memory advantage. The tendency to resume did hold | Save the exact stage and offer one-tap resume |
| "More juice means more fun" | Both none and extreme performed worse than medium and high in one study of 3,018 players | Scale feedback to the action and set a cap |
| "Good performance means the player is in flow" | Chen states that performance does not mirror flow | Combine telemetry with observation and questions |
| "Lazzaro's keys include Serious Fun and People Fun" | The 2004 paper names Hard Fun, Easy Fun, Altered States and The People Factor | Cite the names used in the source |

---

## 2. Core frameworks

### 2.1 MDA (Hunicke, LeBlanc and Zubek, 2004) [Opened]

[Paper](https://users.cs.northwestern.edu/~hunicke/MDA.pdf). Designers build **mechanics**, which create **dynamics** during play, which evoke **aesthetics**. The paper lists eight aesthetics. They are Sensation, Fantasy, Narrative, Challenge, Fellowship, Discovery, Expression and Submission. Time pressure and opponent play can create challenge.

- **Apply it.** Choose 1–3 target aesthetics. Link each to one dynamic, one constant in the core and one measurement.
- **Avoid.** "Make it more fun" with no link to a mechanic, and feedback that lets the leader run away, as in the paper's *Monopoly* example.

| Aesthetic | Dynamic | Constant | Measurement |
|---|---|---|---|
| Challenge | Threats arrive faster than comfortable | `telegraphSec` | First-try clear rate |
| Sensation | A clean dodge feels sharp | `hitstopMs`, `soundGain` | Preference with feedback on and off |
| Fellowship | Friends compare the same run | `seed`, `stage` | Challenge links opened |

### 2.2 Self-Determination Theory (Ryan, Rigby and Przybylski, 2006) [Opened]

[Paper](https://selfdeterminationtheory.org/SDT/documents/2006_RyanRigbyPrzybylski_MandE.pdf). The paper reports four studies. The two most useful results follow.

| Study | Autonomy | Competence | Relatedness |
|---|---|---|---|
| Study 3, four Nintendo 64 games, within-person effect on enjoyment | β = .76 | β = .76 | Not included |
| Study 3, preference for future play | β = .96 | β = .65 | Not included |
| Online-game survey, N = 730, enjoyment | β = .49 | β = .24 | β = .12 |

- **Apply autonomy.** Give at least two viable routes, risks or goals in each stage.
- **Apply competence.** Make controls easy to discover, show what caused a failure and let skill change the outcome.
- **Apply relatedness carefully.** It was measured only in the online-game survey. Do not present it as proven for solo games.
- **Limit.** These are self-reports, and the 730-person sample had 51 women.

### 2.3 Flow (Chen, 2006 and 2007) [Opened]

[MFA thesis](https://www.jenovachen.com/flowingames/Flow_in_games_final.pdf) and [CACM article](https://www.jenovachen.com/flowingames/p31-chen.pdf). Challenge above ability creates anxiety, and challenge below it creates boredom. People differ, so Chen recommends adaptive choices **embedded in the core activity**.

His timing-game prototype grew from 1–2 minutes of play to about 5–12 minutes after players could adjust difficulty. Frequent explicit choices then broke their flow.

- **Apply it.** Put a safe route and a risky route in the same wave. Let movement express the choice.
- **Avoid.** Difficulty pop-ups during or between rounds, and automatic changes based only on deaths or accuracy. The thesis says **"performance does not mirror Flow."**

### 2.4 Pattern learning (Koster) [Opened, slides]

[Original slides](https://www.theoryoffun.com/theoryoffun.pdf) and [10-year follow-up](https://www.raphkoster.com/gaming/gdco12/Koster_Raph_Theory_Fun_10.pdf). Players enjoy finding a pattern. Once they grasp it, they usually "get bored with it and iconify it". When they meet noise and cannot find a pattern, they get frustrated and quit.

- **Apply it.** Teach one rule, vary it, combine it with a known rule, then subvert it.
- **Avoid.** Raising only speed or health, and introducing several unknown rules together.
- **Limit.** The book itself was not opened for this review.

### 2.5 Four Keys (Lazzaro, 2004) [Opened]

[Paper](http://www.xeodesign.com/xeodesign_whyweplaygames.pdf)

| Key in the paper | What it covers | Example beat |
|---|---|---|
| **Hard Fun** | Challenge, strategy and triumph over adversity | Surviving the last wave |
| **Easy Fun** | Curiosity, immersion and exploration | Discovering what an object does |
| **Altered States** | Changes in the player's internal experience | Relaxing, focusing or escaping |
| **The People Factor** | Social experience | Laughing with a friend at a failure |

The paper says best-selling games evoked emotion in at least three of the four keys. The field study covered **30 adult players and 15 non-players**. It was qualitative and says it does not produce statistically significant results.

- **Apply it.** Tag each major beat with a key. Save the largest celebration for a difficult success.

---

## 3. Difficulty and novelty at scale

| Study | Finding | Design use |
|---|---|---|
| [Lomas et al., CHI 2013](https://doi.org/10.1145/2470654.2470668) [Abstract] | Two online math-game experiments with 10K and 70K subjects. In almost all cases, players stayed longer when the game was easier. The most engaging conditions also had the slowest learning | Make Stage 1 easier than feels right to the developer |
| [Lomas et al., CHI 2017](https://doi.org/10.1145/3025453.3025638) [Abstract] | When difficulty was **assigned blindly, the easiest games motivated most**. When players **chose**, moderate difficulty motivated most. Moderate novelty was best, and close games helped | Offer stage selection, add novelty steadily and allow close finishes |

Both studies used educational games. Applying them to arcade games is an inference.

### Stage targets [Default]

| Stage | Purpose | First-try clear rate |
|---|---|---|
| 1 | One rule, generous windows, quick success | 80–90% |
| 2 | One new rule | 60–70% |
| 3 | Combine both rules and add an optional risky route | 45–55% |
| 4 | A twist that breaks a habit | 30–40% |
| 5 | Mastery, chosen by the player | 10–25% |

If a stage misses its range, watch several players before you change a value. The range starts a discussion and does not define a good stage.

### Gentle drop after failure

Chen's *flOw* moves players back slightly after a failure. The function below lowers pressure at the start of the next attempt, then returns to the normal ramp.

```ts
export interface RampInput {
  elapsedSec: number;            // time in this attempt
  consecutiveFailures: number;   // failures on this stage since the last clear
  assist: boolean;               // visible setting, off for daily and shared challenges
}

// Returns 0..1. Map it to telegraph length, gap width or spawn interval in the core.
export function pressure({ elapsedSec, consecutiveFailures, assist }: RampInput): number {
  const base = Math.min(1, 0.2 + elapsedSec / 40);
  if (!assist) return base;
  const relief = Math.min(3, consecutiveFailures) * 0.08;
  const fade = Math.max(0, 1 - elapsedSec / 15);   // relief ends after 15 s
  return Math.max(0.1, base - relief * fade);
}
```

Tell players that assist exists. Turn it off when scores, seeds or ghosts must be comparable.

---

## 4. Near-misses are contested

| Source | Result |
|---|---|
| [Clark et al., *Neuron* 2009](https://pmc.ncbi.nlm.nih.gov/articles/PMC2658737/) [Opened] | In a slot task, near-misses felt less pleasant than full misses and **increased the desire to continue only when the player had arranged the gamble**. Stopping just **past** the target raised the rating (mean z = +0.18). Stopping just **short** lowered it (z = −0.19) |
| [Reid, 1986](https://www.stat.berkeley.edu/~aldous/157/Papers/near_miss.pdf) [Opened] | A near-miss gives useful feedback in a skill game. His own experiments did not find a reliable effect, and he expected frequent near-misses to be self-defeating |
| [Larche et al., 2017](https://doi.org/10.1007/s10899-016-9633-7) [Abstract] | Among 60 *Candy Crush* players, near-misses were the most frustrating outcome and triggered the strongest urge to continue |
| [Pisklak et al., 2020](https://doi.org/10.1007/s10899-019-09891-8) [Abstract] | Persistence experiments with pigeons and humans **failed to support** the effect |
| [Palmer, Ferrari and Clark, 2024](https://doi.org/10.1037/adb0000999) [Abstract] | Preregistered online slot studies found higher motivation, faster play and larger bets after near-misses. Players also rated near-misses **more positively** than full misses, the opposite of the 2009 result and of the authors' own prediction |

Most of these studies used gambling tasks. Transfer to a skill game is uncertain.

### Ethical rule

**Never fabricate, move or rig a result to create a near-miss.** The displayed distance must equal the simulation distance. Do not raise near-miss frequency behind the scenes, and never tie one to a purchase prompt. The 2017 study linked near-misses to continued play in a commercial game, and the 2024 authors describe them as a feature that can be engineered. That is a reason for restraint.

### Report the real signed error

```ts
export type Miss =
  | { kind: 'hit' }
  | { kind: 'near' | 'far'; side: 'over' | 'under'; missBy: number };

// signedError comes from the simulation. Positive means past the target.
export function classifyMiss(signedError: number, tolerance: number, range: number): Miss {
  const missBy = Math.abs(signedError) - tolerance;
  if (missBy <= 0) return { kind: 'hit' };
  return {
    kind: missBy / range <= 0.08 ? 'near' : 'far',   // 8% is a MAGA default
    side: signedError > 0 ? 'over' : 'under',
    missBy,
  };
}

export function missLine(m: Miss, unit: string): string {
  if (m.kind === 'hit') return 'Clear';
  const value = m.missBy.toFixed(1);
  return m.side === 'over' ? `${value}${unit} too far` : `${value}${unit} short`;
}
```

"1.2° too far" also tells the player how to improve, which supports competence whether or not the near-miss effect holds.

---

## 5. Risk, progress and unfinished goals

| Source | Finding | Design use |
|---|---|---|
| [Brown et al., 2022 manuscript](https://biblio.ugent.be/publication/8756103/file/8756105.pdf) [Opened] | A meta-analysis of **607 estimates from 150 articles** found a mean loss-aversion coefficient of **1.955** | Start a risky reward near 2x the amount at stake, then tune [Default] |
| [Kivetz, Urminsky and Zheng, 2006](https://s3.amazonaws.com/fieldexperiments-papers2/papers/00658.pdf) [Opened] | Customers with a 12-stamp card and 2 stamps already filled finished in 12.7 days. A plain 10-stamp card took 15.6 days. Effort dropped after the reward and rose again toward the next | Show the next goal right after a clear |
| [Nunes and Drèze, 2006](https://doi.org/10.1086/500480) [Abstract] | Presenting 8 steps as 10 with 2 complete raised completion and shortened the time | Count the tutorial clear as genuine stage progress |
| [Ghibellini and Meier, 2025](https://doi.org/10.1057/s41599-025-05000-w) [Abstract] | A meta-analysis found **no memory advantage** for unfinished tasks and **a general tendency to resume** them | Restore the exact stage and offer one-tap resume |

- The loss-aversion estimates come from many kinds of decision study. No source here tests 2x as a game reward.
- Reward cards measure purchases. Use the idea to show honest progress, and never inflate a progress bar.
- This review found no dedicated study of push-your-luck games.

---

## 6. Feedback strength has a ceiling

| Source | Finding |
|---|---|
| [Kao, 2020](https://www.sciencedirect.com/science/article/pii/S1875952118300879) [Abstract] | N = 3,018 in an action RPG. **None and Extreme** both reduced play time, player experience, intrinsic motivation and performance compared with **Medium and High** |
| [Kao et al., CHI 2024](https://people.csail.mit.edu/dkao/pdf/3613904.3642656.pdf) [Opened] | N = 1,699, preregistered. **Success-dependent feedback raised all measured motives. Amplification unexpectedly reduced them**, possibly by weakening the sense of agency. Curiosity was the only predictor of voluntary playtime |

- Scale sound, shake and particles to the **quality of the action**.
- Reserve the strongest effect for a rare success.
- Keep the player and next threat visible during every effect.
- Enjoyment ratings and playtime can disagree. The 2024 study found no significant link between them, so measure both.

Production values and code are in [Reference 17](./17-prototype-to-studio-quality-up-playbook.md).

---

## 7. Lessons from developers

These are first-hand accounts. They explain decisions and do not prove what caused a hit.

| Source | Verified point | Use it for |
|---|---|---|
| [Zach Gage, *Controls You Can Feel*, GDC 2012](https://media.gdcvault.com/gdc2012/slides/Summit_Smartphone%20%26%20Tablet/Gage_Zach_ControlsYouCanFeel.pdf) [Opened] | Touch controls must be designed along with the game, and "interaction possibility dictates game possibility". Tactility covers the whole experience of physical interaction | Prototype on a phone early. Test press, release and cancel separately |
| [Anthony Giovannetti, *Slay the Spire*, GDC 2019](https://media.gdcvault.com/gdc2019/presentations/Giovannetti_Anthony_SlayTheSpire.pdf) [Opened] | The team combined a metrics server, playtester chat and frequent builds. One slide warns, "Data is evidence, but not a conclusion." | Pair numbers with observation. Change one variable at a time |
| [Josh Wardle, *Wordle* interview transcript](https://syntax.fm/show/430/creator-of-wordle-josh-wardle/transcript) [Opened] | One shared puzzle per day. A player in New Zealand began typing results as an emoji grid, and Wardle then built it into the game. The grid tells your story without spoiling the answer | Daily seed and spoiler-free result text |
| [Gabriele Cirulli, *2048* retrospective, 2014](https://medium.com/@gabrielecirulli/2048-success-and-me-7dc664f7a9bd) [Opened] | A weekend prototype with quick animation and open source that spread through its community | Release a small version early. Do not credit one feature for its success |

---

## 8. Checklists

### Onboarding
- [ ] The first screen shows the player, the goal and the danger.
- [ ] The first input works within 3 s and changes something visible. [Default]
- [ ] The first success arrives within 15 s. [Default]
- [ ] No text dialog is needed before play.
- [ ] A new player can explain one failure in their own words.

### Flow and autonomy
- [ ] Each stage has at least two viable routes, risks or goals.
- [ ] Difficulty choices happen through play or stage selection.
- [ ] No prompt interrupts a run.
- [ ] Every failure shows its cause.
- [ ] Retry works during the failure animation.

### Difficulty ramp
- [ ] Each stage introduces no more than one new rule.
- [ ] Stage 1 passes with clumsy input and fails with no input or one held button.
- [ ] Every wave has a reachable safe path, verified by a bot.
- [ ] Input just inside a forgiveness window works, and input just outside fails.
- [ ] Assist is visible and disabled in comparable challenges.

### Honest feedback
- [ ] The displayed miss equals the simulation distance.
- [ ] Results are identical with effects on or off.
- [ ] Feedback rises with action quality and stops at a cap.
- [ ] Reduce Motion keeps every threat readable.

### Telemetry
- [ ] `run_start` with stage, attempt, seed type and assist
- [ ] `run_end` with result, duration, cause, miss kind and `missBy`
- [ ] `retry` with delay after failure
- [ ] `route` with safe or risky choice
- [ ] `quit` with consecutive failures
- [ ] No personal data beyond what the feature needs, with consent where the law or platform requires it

---

## 9. Test the idea

Compare near and far misses with real runs. A higher retry rate alone does not prove cause, since near-misses also happen to better players. For a causal answer, randomize the **presentation** of the same real miss, such as showing the distance to half the players.

```ts
export interface RunEnd { miss: 'near' | 'far'; showedDistance: boolean; retried: boolean }

export interface Cell { runs: number; retryRate: number }

export function retryByTreatment(runs: readonly RunEnd[]): Record<string, Cell> {
  const out: Record<string, Cell> = {};
  for (const miss of ['near', 'far'] as const) {
    for (const showedDistance of [true, false]) {
      const group = runs.filter((r) => r.miss === miss && r.showedDistance === showedDistance);
      const retried = group.filter((r) => r.retried).length;
      out[`${miss}:${showedDistance ? 'shown' : 'hidden'}`] = {
        runs: group.length,
        retryRate: group.length === 0 ? NaN : retried / group.length,
      };
    }
  }
  return out;
}
```

1. Write the question, the metric and the stopping point before the test.
2. Assign each player to one version, and count players as well as runs.
3. Watch at least five new players without helping them. [Default]
4. Remove the special treatment if it does not help voluntary retries, or if players report that it feels manipulative.

---

## 10. What this guide does not establish

- Findings from math games, slot machines, retail cards and one action RPG may not transfer to your genre.
- No threshold here predicts retention, revenue or virality.
- The Nijman, Jonasson and Purho, and Sakurai talks were not verified for this guide, so no number is credited to them.
- An automated pass confirms structure. People decide whether the game is fun.
