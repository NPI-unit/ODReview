# Determinants of RBC shape along the stomatocyte–discocyte–echinocyte (SDE) sequence

Notes for the German report. "[foundational]" = pre-2015 classic. "[prior knowledge, not re-fetched]" = citation known to the researcher but not opened in this session; verify before final use.

## 1. Membrane mechanics: bilayer couple / ADE, spectrin skeleton, reduced volume; continuum vs discrete states

### Takeaway
The full SDE sequence is reproduced by minimising bending (ADE) + spectrin stretch/shear energy at fixed area and volume while varying a single parameter, the relaxed leaflet area difference ΔA0. The whole sequence (stomatocyte III to echinocyte III) spans only about 3 percentage points of relative area difference, so shape is extremely sensitive to tiny leaflet imbalances. Models describe a continuum of minimum-energy shapes with metastability and hysteresis in places, not a set of strictly discrete states. Newer models (2017–2025) add reduced volume, skeleton reference shape and skeleton–bilayer detachment as further axes.

### Cited findings
- **Bilayer-couple hypothesis [foundational]:** the two leaflets respond differently to perturbants. Agents that expand the outer leaflet relative to the inner one cause crenation (echinocytes); agents that expand the inner leaflet cause cupping (stomatocytes). Anionic amphipaths partition preferentially into the outer leaflet, cationic ones into the inner leaflet (attracted by inner-leaflet PS). — Sheetz MP, Singer SJ (1974) PNAS 71:4457–4461, https://doi.org/10.1073/pnas.71.11.4457 [prior knowledge, not re-fetched]
- **Lim, Wortis & Mukhopadhyay [foundational]:** model energy F = F_ADE (bending + area-difference elasticity) + F_MS (membrane-skeleton stretch/shear, with nonlinear terms needed for the large strains in echinocytes II/III and stomatocyte III). The full SDE sequence comes from varying one parameter, the effective relaxed area difference. — Lim GHW, Wortis M, Mukhopadhyay R (2002) PNAS 99:16766–16769, https://doi.org/10.1073/pnas.202617299 ; full text https://pmc.ncbi.nlm.nih.gov/articles/PMC139218
  - Parameters: A = 140 µm², V = 100 µm³, κb = 2.0×10⁻¹⁹ J (~48 kBT), κ̄/κb = 2/π, μ = Kα/2 = 2.5×10⁻⁶ J/m², skeleton reference shape reduced volume v0 = 0.95 (oblate). — same source
  - Effective relaxed area difference (in %) at which each shape is the minimum-energy state: stomatocyte III −0.858; stomatocyte II −0.358; stomatocyte I 0.072; discocyte 0.143; echinocyte I 1.717; echinocyte II 1.788; echinocyte III 2.003. The whole sequence spans ≈2.9 percentage points, which the authors call "exquisite sensitivity". — same source
  - Metastability and hysteresis occur for some parameters, with energy barriers ≫ kBT. Under thermal fluctuations the echinocyte I shape becomes irregular. — same source
  - The skeleton reference state matters: with a spherical reference (v0 = 1) discocytes disappear and knizocytes appear. A flatter reference (v0 < 0.95) shrinks the stomatocyte I region and degrades the echinocyte II/III shapes. — same source
  - The paper lists the echinocytogenic agents (anionic amphipaths, high salt, high pH, ATP depletion, cholesterol enrichment, proximity to glass) and the stomatocytogenic ones (cationic amphipaths, low salt, low pH, cholesterol depletion). It says explicitly that whether all of them act only through ΔA0 is a hypothesis that remains untested. — same source
- **Echinocyte spicules [foundational]:** spicule number, shape and spacing follow from the balance between bending and skeleton stretch/shear. The skeleton is what turns a budding tendency into a regular array of spicules. — Mukhopadhyay R, Lim GHW, Wortis M (2002) Biophys J 82:1756–1772, https://doi.org/10.1016/S0006-3495(02)75527-6 ; preprint https://arxiv.org/abs/cond-mat/0108122
- **Phase diagram over reduced volume × reduced area difference:** an enhanced spring-particle model reproduces the full SDE sequence and proposes, for the first time, shape-category boundaries in the reduced volume / reduced membrane area difference plane. — Chen M, Boyle FJ (2017) J Biomech Eng 139(12):121009, https://doi.org/10.1115/1.4037590
- **Coarse-grained bilayer-couple model validated against 3D confocal shapes:** adds a total-curvature constraint to the area, volume and ΔA constraints. Used to study how reduced cell volume and the elastic length scale affect SDE transitions. — Geekiyanage NM et al. (2019) PLoS One 14:e0215447, https://doi.org/10.1371/journal.pone.0215447
- **Shape-dependent stiffness:** in simulated optical-tweezers stretching, stomatocytes and echinocytes are stiffer than discocytes, consistent with experiments. The spectrin network dominates the deformation response. — Geekiyanage NM et al. (2020) Biomech Model Mechanobiol 19:1827–1843, https://doi.org/10.1007/s10237-020-01311-w
- **Two-component model (2025):** a dissipative particle dynamics model with bilayer–skeleton detachment and cytoskeletal reorganisation yields six typical SDE shapes. In this model the discocyte → stomatocyte transition is governed mainly by dimensionless bending rigidity. Echinocyte formation depends jointly on bending rigidity, a target cytoskeleton shrinkage ratio and the connection pattern; these decide whether spicules or bumps form. — Wen H, Li X, Lu Y, Liu X, Hu G (2025) Biophys J 124:267–283, https://doi.org/10.1016/j.bpj.2024.12.001
- **Ionic strength enters via leaflet tension:** with rising ionic strength, counterion adsorption increases more strongly on the outer leaflet and expands it relative to the inner leaflet, pushing cells toward echinocytes. Low ionic strength pushes them toward stomatocytes. This is consistent with the bilayer couple. — Tachev KD, Danov KD, Kralchevsky PA (2004) Colloids Surf B 34:123–140, https://doi.org/10.1016/j.colsurfb.2003.12.011 [foundational]

### Inferences
- Because ~3 % of relative area difference covers the whole sequence, very small lipid redistributions are enough to change shape: per-mille changes in inner- vs outer-leaflet lipid amount, or in amphipath partitioning. This makes cells in vitro very sensitive to preparation artefacts (glass, buffer, pH, time).
- The grades echinocyte I/II/III and stomatocyte I/II/III are convenient bins on a continuous energy landscape. Bistability or hysteresis can make some transitions look abrupt.
- Spheroechinocytes and spherocytes have lost area relative to volume (their reduced volume is close to 1). That is a different axis from ΔA0, which explains why they cannot simply be "reversed" by restoring the leaflet balance (see section 5).

### Gaps
- No direct experimental measurement in this session of the ΔA0 change caused by a given biochemical treatment. Lim et al. say this is untested.
- Not pursued here: the "skeleton-only" view (skeleton remodelling drives the shape) and Svetina/Iglič-type alternative models.

## 2. Biochemical drivers

### Takeaway
Most drivers act by changing the leaflet area balance, either directly (amphipaths, lipid metabolism, PIP2/PA loss in ATP depletion) or indirectly via cell volume (Ca²⁺ → Gardos → dehydration). Cytoplasmic pH acts through a protein–membrane mechanism rather than via membrane potential. ATP-depletion echinocytosis is not mediated by Ca²⁺.

### Cited findings
**ATP depletion**
- ATP-depleted cells crenate. The proposed mechanism is degradation of PIP2 and phosphatidic acid, which reduces inner-leaflet area (bilayer couple). — Ferrell JE Jr, Huestis WH (1984) J Cell Biol 98:1992–1998, https://doi.org/10.1083/jcb.98.6.1992 [foundational]
- Ca²⁺ does not mediate the shape change after ATP depletion. — Ferrell JE Jr, Huestis WH (1982) Biochim Biophys Acta (title: "Calcium does not mediate the shape change that follows ATP depletion in human erythrocytes"), cited in https://pmc.ncbi.nlm.nih.gov/articles/PMC2113039 [foundational]
- In sheep RBCs, phosphoinositide degradation parallels the discocyte → echinocyte transition in the early phase. — cited via search result; source record https://www.tandfonline.com/doi/abs/10.3109/09687689809027515 (Mol Membr Biol 1998) [foundational; full text not read]
- The discocyte → spheroechinocyte transformation during ATP depletion with Ca²⁺ accumulation reverses once ATP and Ca²⁺ return to normal. It becomes irreversible after prolonged glucose-free incubation or high intracellular Ca²⁺. — Nature letter, https://www.nature.com/articles/274505a0.pdf (Nature 274, 1978) [foundational; authors not verified in this session]

**Intracellular Ca²⁺, Gardos channel (KCNN4), Piezo1**
- A rise in intracellular Ca²⁺ opens the Gardos channel → K⁺ efflux → rapid dehydration. Normally PMCA extrudes Ca²⁺ and keeps the channel closed. Piezo1-mediated Ca²⁺ influx can activate Gardos and dehydrate the cell. — Flatt JF, Bruce LJ (2018) Front Physiol 9:367, https://doi.org/10.3389/fphys.2018.00367
- Over the cell's lifespan a declining Na⁺/K⁺ pump would cause swelling. PIEZO1 and Gardos together offset it and keep volume stable. The discoid shape represents an optimal volume-to-area ratio. Deformability is compromised when the OVR (a volume index used in this review) is above 65 % (swelling) or below 50 % (dehydration). — Lew VL, Tiffert T (2017) Front Physiol 8:977, https://doi.org/10.3389/fphys.2017.00977
- Intracellular Ca²⁺ is controlled mainly by PMCA1/PMCA4. Under a permanent Ca²⁺ leak, PMCA activity rapidly depletes ATP, linking the Ca²⁺ and ATP routes to echinocytosis. — Kaestner L, Bogdanova A, Egée S (2020) "Calcium channels and calcium-regulated channels in human red blood cells", Adv Exp Med Biol 1131:625–648, https://doi.org/10.1007/978-3-030-12457-1_25 [prior knowledge for the DOI]; the ATP-depletion point comes from a 2013 review in the same search, https://pmc.ncbi.nlm.nih.gov/articles/PMC3676817
- Piezo1 links mechanical forces to RBC volume; gain-of-function causes dehydration (hereditary xerocytosis). — Cahalan SM et al. (2015) eLife 4:e07370, https://doi.org/10.7554/eLife.07370 [prior knowledge, not re-fetched]
- Hemodialysed uremic patients: echinocytosis correlates with high erythrocyte Ca²⁺ content. — PubMed 11453880, https://pubmed.ncbi.nlm.nih.gov/11453880/

**pH**
- Cytoplasmic pH change is necessary and sufficient for the pH-induced shape changes: low pH → stomatocytes, high pH → echinocytes. Changing cell water or cell Cl⁻ alone does not alter shape. — Gedde MM, Davis DK, Huestis WH (1997) Biophys J 72:1234–1246, https://doi.org/10.1016/S0006-3495(97)78770-8 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC1184506
- Membrane potential has no independent effect: cells stay discoid from −45 to +45 mV. — Gedde MM, Huestis WH (1997) Biophys J 72:1220–1233, https://doi.org/10.1016/S0006-3495(97)78769-1 ; https://pmc.ncbi.nlm.nih.gov/articles/PMC1184505
- Shape depends nonlinearly on cell pH, with a broad plateau of normal discoid shape. ATP-depleted cells (with altered PIP2) still respond to pH like controls, so changes in lipid asymmetry are not required for pH-driven shape change. — Gedde MM, Yang E, Huestis WH (1995) Blood, "Shape response of human erythrocytes to altered cell pH", https://katalog.lib.cas.cz/KNAV/EdsRecord/edo,ejs57025784 [foundational]
- Intact cells keep a normal shape between cell pH 6.3 and 7.9. They invaginate (become stomatocytes) below this range and evaginate (become echinocytes) above 7.9. Isolated membranes do the opposite; resealing them restores the intact-cell behaviour. The authors explain this with a protein–membrane interaction that counteracts pH effects of the spectrin skeleton and suggest it protects against splenic removal at moderately acidic pH. — Gedde MM, Yang E, Huestis WH (1999) Biochim Biophys Acta 1417:246–253, https://doi.org/10.1016/S0005-2736(99)00007-3 [foundational]

**Amphipathic drugs**
- Drugs that intercalate in the outer leaflet cause echinocytosis; drugs in the inner leaflet cause stomatocytosis. Chlorpromazine, clomipramine, citalopram, clonazepam and diazepam induced reversible stomatocytosis. Phenytoin induced echinocytosis. Levetiracetam, valproic acid and phenobarbital had no effect. — Reinhart WH et al. (2014) Toxicol In Vitro 28:1274–1279, https://doi.org/10.1016/j.tiv.2014.06.008

**Lipids (LPC, FFA, LPA, cholesterol, asymmetry)**
- Raising plasma lysolecithin (LPC) or free fatty acids produces echinocyte → spherocyte changes, graded by how much lipid enters the membrane. They come with changes in surface area, surface charge and osmotic fragility. — classic study surfaced in search, https://pmc.ncbi.nlm.nih.gov/articles/PMC424351 [foundational; authors and year not verified]
- Plasma enriched in lysophosphatidic acid, together with ATP depletion, transforms discocytes into echinocytes. — abstract via https://katalog.lib.cas.cz/KNAV/EdsRecord/edb,88427730 [details not verified]
- Cholesterol enrichment is echinocytogenic and depletion stomatocytogenic. — listed in Lim et al. 2002, https://pmc.ncbi.nlm.nih.gov/articles/PMC139218
- In liver disease, echinocytes are generated from discocytes by abnormal HDL. — Owen JS, Brown DJC, Harry DS et al. (1985) J Clin Invest, https://www.jci.org/articles/view/112237 [foundational; author list from prior knowledge]

### Inferences
- There are two partly independent routes to echinocytes. (a) A leaflet-area route: ATP depletion with PIP2/PA loss, outer-leaflet amphipaths, LPC/FFA, high pH. (b) A volume route: Ca²⁺ → Gardos → K⁺/water loss. Dehydration changes the reduced volume and tends toward spheroechinocytes or xerocytes. Sustained Ca²⁺ load also consumes ATP via PMCA, coupling (b) to (a).
- Oxidative stress, band 3 clustering and flippase (ATP11C) / scramblase (TMEM16F) effects on shape were not sourced in this session (see Gaps). Mechanistically, PS scrambling to the outer leaflet would add outer area (echinocytogenic), and loss of flippase activity under ATP depletion would act in the same direction. This is the researcher's inference, not a sourced finding.

### Gaps
- No quantitative Ca²⁺ threshold (µM) or ionophore time course for Ca²⁺-induced echinocytosis was found in this session. Search results did not cover A23187/ionomycin kinetics.
- No 2015–2026 primary source found here directly on flippase/scramblase or oxidative stress → shape. Band 3 is only covered as an ageing tag (section 3) and as a proposed albumin mechanism (section 4).
- No ATP threshold (mM) or ATP-depletion time course (hours at 37 °C) was extracted.

## 3. Cell age: morphology in vivo

### Takeaway
As RBCs age they lose membrane by vesiculation and lose volume and Hb, and become denser. Cell density rises mostly early in the lifespan. The shape trajectory is toward smaller, denser, more spherical cells. Echinocytosis of old cells in vitro is strongly influenced by leukocyte contamination.

### Cited findings
- A typical human RBC loses about 30 % of its volume and 20 % of its Hb over its lifespan. In the model, vesicle shedding accounts for the membrane loss but not the volume/Hb loss. — Malka R, Delgado FF, Manalis SR, Higgins JM (2014) PLoS Comput Biol 10:e1003839, https://doi.org/10.1371/journal.pcbi.1003839
- In labelled-cell studies in humans, old cells are on average denser. The density shift happens mainly in the first 1–2 weeks as cells leave the light fractions. — Franco RS et al. (2013), https://pmc.ncbi.nlm.nih.gov/articles/PMC4067949
- Light density fractions are rich in reticulocytes and young cells. Dense fractions are more heterogeneous in volume and age, and combining density with volume separation improves age resolution. — Bosman GJCGM (2013) Front Physiol, https://pmc.ncbi.nlm.nih.gov/articles/PMC3866658
- Ageing involves membrane and Hb loss by vesiculation → increased density. Senescence tags are desialylated glycophorins, band 3 aggregates bound by naturally occurring antibodies, exposed PS and altered CD47–SIRPα. Omitting leukocyte removal strongly affects age-sensitive properties such as haemolysis, echinocytosis, vesicle release and PS exposure. — Lutz HU, Bogdanova A (2013) Front Physiol 4:387, https://doi.org/10.3389/fphys.2013.00387
- Biotinylation studies show density rising mainly over the first ~4 weeks (possibly a method artefact). A terminal density reversal in a small fraction of old cells has been proposed. — https://doi.org/10.3389/fphys.2013.00387 ; https://www.frontiersin.org/articles/10.3389/fphys.2013.00376/full
- Volume stability over the lifespan comes from the balance of the pump leak with PIEZO1 and Gardos. The final phase of the lifespan involves dehydration or swelling outside the deformable window. — Lew & Tiffert 2017, https://doi.org/10.3389/fphys.2017.00977

### Inferences
- MCHC rises with age as volume falls more than Hb (≈30 % vs 20 %). This is a dehydration/density axis consistent with drift toward a higher reduced volume and spheroidal shapes, rather than a fixed echinocyte or stomatocyte state.

### Gaps
- No quantitative 2015–2026 data found here on the proportions of echinocytes or stomatocytes in age-separated density fractions in vivo.

## 4. Plasma factors: albumin, LPC, fatty acids, uremia; reversibility in plasma

### Takeaway
Plasma, and albumin specifically, is anti-echinocytic. Albumin extracts echinocytogenic lipids and/or acts via band 3. It reverses storage and glass-induced echinocytosis within minutes. LPC/FFA in plasma, abnormal HDL (liver disease) and uremia (high Ca²⁺ in RBCs) promote echinocytes.

### Cited findings
- Echinocytosis was partly reversible in buffer with 0.2 % albumin. Proteins of similar size (dextran 70, heat shock protein, protein C) had no effect. — Reinhart WH et al. (2014) Clin Hemorheol Microcirc 56, https://content.iospress.com/articles/clinical-hemorheology-and-microcirculation/ch1682
- Adding 20 % albumin to stored units, or washing them in 0.2 % albumin, reversed storage echinocytosis toward discocytes at the end of shelf life. — Reinhart WH et al. (2015) Clin Hemorheol Microcirc 60, "Albumin reverses the echinocytic shape transformation of stored erythrocytes", https://pubmed.ncbi.nlm.nih.gov/25261435
- Washing in 1 % HSA specifically reduces echinocytosis and improves in-vitro microvascular perfusion. No shape recovery after washing in saline, buffer or plasma. — Reinhart WH et al. (2015) Transfusion, https://pmc.ncbi.nlm.nih.gov/articles/PMC4536109
- Mechanism is disputed: Wong and colleagues propose that albumin reverses echinocytosis by dehydrating cells via band 3 anion exchange, rather than by binding echinocytogenic molecules. — reported in the same search results (Reinhart group / Wong et al.); primary Wong paper not opened [gap]
- Elevated plasma LPC is found in lipoprotein lipase deficiency and is proposed to contribute to the haemolysis. — https://pubmed.ncbi.nlm.nih.gov/7752915/
- LPC/FFA-induced echinocyte → spherocyte changes. — https://pmc.ncbi.nlm.nih.gov/articles/PMC424351
- Liver disease: abnormal HDL generates echinocytes. — https://www.jci.org/articles/view/112237
- Uremia: echinocytosis is linked to high RBC Ca²⁺ in hemodialysed patients. — https://pubmed.ncbi.nlm.nih.gov/11453880/
- The "glass effect" (proximity to glass) is echinocytogenic. — Lim et al. 2002, https://pmc.ncbi.nlm.nih.gov/articles/PMC139218

### Inferences
- Lu & Shevkoplyas found no recovery in autologous supernatant, and Reinhart found none after washing in plasma. So not every plasma-like medium reverses echinocytes: storage supernatant contains echinocytogenic lipids and microvesicles, and albumin concentration matters. Whether fresh autologous plasma reverses echinocytes probably depends on its albumin and LPC load.

### Gaps
- No quantitative LPC or FFA concentration thresholds (µM) for echinocytosis were extracted.
- The uremic toxin(s) responsible for burr cells are not resolved by the sources found.

## 5. Reversibility and time scales

### Takeaway
Echinocytes I–III and stomatocytes from lipid, pH or amphipath perturbation are generally reversible within minutes once the cause is removed. Spheroechinocytes and spherocytes, which have lost membrane by vesiculation, are irreversible and fragile. ATP depletion becomes irreversible after prolonged depletion or high Ca²⁺.

### Cited findings
- Single-cell washing of 4–6-week stored RBCs:
  - About 57 % of echinocytes recovered at least one morphological class in 1 % HSA, versus ≈36 % in saline. Most change happened in the first 10 min.
  - Recovery ran spicule loss → contour smoothing. Nearly a quarter of E2 cells reached discocyte in HSA; no E3 cell did in saline.
  - Stomatocytes and spheroechinocytes/spherocytes did not recover, and about one third of SE/S cells lysed within 10 min.
  - In autologous supernatant there was no recovery and cells kept deteriorating.
  - Morphology index (S = −1, D = 0, E1 = 1, E2 = 2, E3 = 3, SE/S = 4, ghost = 5) in HSA went 1.57 → 1.03 (10 min) → 0.99 (20 min). In saline it went 1.54 → 1.21.
  — Lu M, Shevkoplyas SS (2020) Transfusion 60:2370–2378, https://doi.org/10.1111/trf.15979
- An SEM storage study classified echinocytes and stomatocytes as reversible, and spheroechinocytes, spherocytes and degenerated forms as irreversible. Substantial morphological improvement was seen only within the first 28 days of storage. — https://pmc.ncbi.nlm.nih.gov/articles/PMC4111826 (Blood Transfus 2014) [authors not verified]
- Hypothermic storage moves cells discocyte → echinocyte → fragile spherocyte, at different rates per cell, giving a heterogeneous mixture. — https://pmc.ncbi.nlm.nih.gov/articles/PMC5589709 (2017)
- Rejuvenation only partially reverses storage-induced mechanical damage. — Barshtein G et al., https://pmc.ncbi.nlm.nih.gov/articles/PMC4086768
- ATP/Ca²⁺ spheroechinocytes reverse after ATP and Ca²⁺ are restored, but not after prolonged glucose-free incubation or high Ca²⁺. — https://www.nature.com/articles/274505a0.pdf [foundational]
- Drug-induced stomatocytosis (chlorpromazine etc.) is reversible. — Reinhart et al. 2014, https://doi.org/10.1016/j.tiv.2014.06.008
- The classic grading of spiculed cells (echinocyte I–III, spheroechinocyte) is from Brecher G, Bessis M (1972) Blood 40:333–344, https://doi.org/10.1182/blood.V40.3.333.333 [foundational; prior knowledge, not re-fetched]

### Inferences
- In mechanical terms, reversible transitions change ΔA0 at constant area and volume. Irreversible ones lose membrane area (vesiculation of spicule tips) and thus raise reduced volume: the spheroechinocyte is the point of no return. Stomatocytes failing to recover on washing (Lu & Shevkoplyas) may reflect dehydration or volume change during storage rather than the leaflet balance. This is an inference.

### Gaps
- No precise kinetics (seconds vs minutes) found for pH- or amphipath-induced shape changes or their reversal. From classic literature these are known to be fast (seconds to minutes), but that was not sourced in this session.
