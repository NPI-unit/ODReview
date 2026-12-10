# R1m: segmentation by rank, how the rounds split (2026-12-10)

**Question:** Does the new segmentation by rank lose any nucleus compared with ft alone? How do the rounds split when the study has only ft, or ft and InstanSeg?

**Data:** The study "Blind P2ME02R2" (7 images, 013–019), read-only. The truth is 136 certain nuclei; 77 of them are pale, meaning less than 15 grey values darker than the background. The ft masks come from the existing cache. InstanSeg ran live on the original RGB. Objects in the edge margin are dropped, as in R1k. Script: `scratchpad/r1m/eval_rank.py`, which uses `detection.rank.rank` and `split`.

## Result

| | Objects | Round 1 | Round 2 | True found | in round 1 | in round 2 | Pale found | of them in round 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| only ft (pale limit 15) | 165 | 73 | 92 | 120 | 59 | 61 | 61 | 61 |
| ft + InstanSeg (≥ 2 models) | 214 | 73 | 141 | 120 | 60 | 60 | 61 | 60 |

- **No nucleus is lost.** With ft alone, rounds 1 and 2 together are exactly ft's objects; a test pins this (`test_rank`, `test_segment_cache`). ft+InstanSeg finds the same 120 true nuclei.
- **InstanSeg brings no extra true nucleus.** It adds 49 objects, all of them in round 2 and none of them true. This matches R1k: InstanSeg finds no pale nucleus that ft misses.
- **The pale split does what round 2 is for.** All 61 pale nuclei that were found land in round 2. Round 1 holds 59 true nuclei among its 73 objects.

## Consequence

- The default stays "only ft". InstanSeg in second place makes round 2 longer, by 49 objects on these 7 images, without finding anything new.
- The station shows the counts on the preview image, so you can see this before saving.

The comparison to before: the old app run (blind_eval.json, before further annotation) had ft at 117 of 130. The truth set has grown since then, so the numbers are not directly comparable. The ranked path uses the same ft masks unchanged, so it cannot find fewer.
