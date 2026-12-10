# Quantifying RBC morphology: discrete classes vs continuous indices, 3D/label-free imaging, machine learning, and the continuum question

Note: the session was capped at about 20 tool calls. Items marked "(not verified this session)" are from background knowledge and need checking before citing.

## 1. Continuous scores vs percentage-of-class counts (MI, Bessis, echinocyte index); dichotomization

### Takeaway
Storage and shape studies usually report class percentages and/or a weighted-average "morphology index" (MI) built on the Bessis stomatocyte–discocyte–echinocyte (SDE) series. Automated scoring is reproducible in aggregate, but single-class CVs reach 21% or more for intermediate or rare classes. Even within the discrete paradigm, class boundaries overlap in simple geometric features. Statistics papers show that cutting a continuous variable into categories costs power: splitting at the median gives about 65% efficiency, roughly equivalent to discarding a third of the data.

### Cited Findings
- Conventional storage studies report "percentage of cells in each class and/or a weighted-average morphology score". Piety et al. (2015) refer to that score but do not define weights themselves. — [Piety, Gifford, Yang, Shevkoplyas 2015, Vox Sang 109:221–230, doi:10.1111/vox.12277](https://pmc.ncbi.nlm.nih.gov/articles/PMC4669964/)
- Piety 2015: 1,367,852 single stored RBCs (6 units, 6–8 weeks, 108 experiments) classified automatically into D, E1, E2, E3, SE, S, ST1 and ST2. Accuracy against manual labels was 91.9% at low resolution and 75.3% at high resolution (8 classes). — [Piety 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4669964/)
- Reproducibility in Piety 2015 (5 repeats of one unit, 66,161 cells), by class CV: D 7.5%, E1 13.3%, E2 8.0%, E3 21.4%, SE 4.0%, S 5.1%, ST1 21.2%, ST2 122.9% (rare class). Intermediate classes such as E3 and ST1 are noisiest, which fits the idea that their boundaries are arbitrary. — [Piety 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4669964/)
- Mean diameters overlap heavily between classes: D 7.80±0.49, E1 7.61±0.63, E2 7.02±0.61, E3 6.47±0.42, SE 6.01±0.26, S 6.02±0.27, ST1 6.95±0.61 µm. Size alone forms a graded continuum along the SDE series. — [Piety 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4669964/)
- Manual counts typically use 200–1,500 cells, which Piety et al. argue leaves sampling error relative to the heterogeneity of a unit (about 2×10^12 cells). — [Piety 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4669964/)
- An open-source deep ensemble (Darknet-19, MobileNetV2, ShuffleNet, NASNet-Mobile) reached about 98% accuracy on stored-RBC SDE classes, compared with 73% for an earlier algorithm. Cell tracking showed some sphero-echinocytes recovering to early echinocytes after an albumin wash. — [Routt, Yang, Piety, Lu, Shevkoplyas 2023, Sci Rep 13:3152, doi:10.1038/s41598-023-30214-w](https://www.nature.com/articles/s41598-023-30214-w)
- In expert annotation of 52,000+ RBCs by five researchers, experts disagree on about 18% of cells, and intra-expert agreement is about 79%. A CNN reached about 76.7% agreement with experts on 7 classes, so the human class ground truth itself caps accuracy. — [Doan et al. 2020, PNAS 117:21381, doi:10.1073/pnas.2001227117](https://ui.adsabs.harvard.edu/abs/2020PNAS..11721381D/abstract); [Canadian Blood Services summary](https://www.blood.ca/en/hospital-services/transfusion-practice/research-units/machine-learning-throws-away-buckets-better)
- Doan et al.'s weakly supervised "Self-learned Morphological Index" (SMI) correlated better with hemolysis than the conventional expert MI. — [Canadian Blood Services summary of Doan 2020](https://www.blood.ca/en/hospital-services/transfusion-practice/research-units/machine-learning-throws-away-buckets-better)
- A morphological MI from imaging flow cytometry tracked manual microscopy, with IFC on average 3.9% higher. — Pinto et al. 2019, Cytometry A, doi:10.1002/cyto.a.23846 (snippet only; [full text blocked, 403](https://onlinelibrary.wiley.com/doi/10.1002/cyto.a.23846))
- A CNN-based "lesion index" (% irreversible spherical shapes) predicted hemolysis in RBC concentrates and was unaffected by reversible shear-induced stomatocytes in microfluidics. — [Unbiased morphometric assessment of RBC storage lesion…, Transfus Med Hemother 52(3):190 (Karger)](https://karger.com/tmh/article/52/3/190/911897/Unbiased-Morphometric-Assessment-of-Red-Blood-Cell)
- Dichotomization: "much information is lost, so the statistical power to detect a relation… is reduced". — [Altman & Royston 2006, BMJ 332:1080, doi:10.1136/bmj.332.7549.1080](https://pmc.ncbi.nlm.nih.gov/articles/1458573)
- A median split of a normal variable has 65% asymptotic efficiency (about one third of data lost). Data-derived "optimal" cutpoints cause serious bias, and dichotomization causes residual confounding. — [Royston, Altman, Sauerbrei 2006, Stat Med 25:127–141, doi:10.1002/sim.2331](https://www.researchgate.net/profile/Ariel-Linden/post/When_does_using_binary_variables_converted_from_numeric_in_linear_regression_make_sense/attachment/59d638c4c49f478072ea597f/AS%3A273704666238998%401442267685986/download/Royston_dich_contiuous_vars_2005.pdf)
- Foundational (not verified this session): the Bessis SDE nomenclature (Bessis M., 1972/1973, "Red cell shapes. An illustrated classification and its rationale"). The classic MI assigns scores of about −1 to −4 for stomatocytes and spherocytes, 0 for discocytes and +1 to +5 for echinocytes, then averages them.

### Inferences
- Class percentages are a coarse-grained readout of an underlying ordinal or continuous axis. The weighted MI is already an attempt to recover that axis, but its weights are arbitrary integers.
- A per-cell continuous score (regression output or a learned embedding coordinate) should detect subtle shifts more sensitively than class fractions, by the Royston/Altman efficiency argument. The SMI-versus-MI hemolysis result is direct empirical support.
- Interobserver disagreement (about 18%) concentrates at class boundaries. A continuous score turns this boundary noise into small numeric differences instead of label flips.

### Gaps
- Fujii/Brecher shape scores and a formally defined "echinocyte index": original sources were not located this session.
- I found no study that directly compares statistical power for the same dataset analysed as MI, class percentages and a continuous per-cell score. That is the inference above, not a measured result.
- Interobserver kappa values for manual MI were not retrieved.

## 2. 3D and label-free imaging (DHM, QPI, ODT, imaging flow cytometry, AFM, confocal)

### Takeaway
QPI, DHM and ODT add volume, thickness profile, surface area, sphericity, dry mass or Hb content and membrane fluctuations. These measurements are continuous by construction and capture storage effects such as surface-area loss and sphericity rise before overt class change. 3D confocal with spherical harmonics gives full surface detail for fixed cells. Imaging flow cytometry gives throughput of about 10^5–10^6 cells but only 2D brightfield. Recent ML can partly infer 3D shape from partial (2D) observations.

### Cited Findings
- 3D QPI (KAIST, Park group) measured surface area, sphericity, Hb content and membrane fluctuation (deformability) in the same individual cells over 6 weeks of storage. Without CPDA-1, surface area fell 16% by day 5 and 33% by day 13 (discocyte to spherocyte, with rising sphericity). With CPDA-1, morphology and deformability were maintained up to 6 weeks, but cell-to-cell variation in surface area grew. — [Park H. et al. 2016, Sci Rep 6:34257, doi:10.1038/srep34257](https://pmc.ncbi.nlm.nih.gov/articles/PMC5048416/)
- High-throughput holographic (QPI) cytometry in microfluidic flow characterized stored RBCs at several time points. Logistic regression classified cells by storage age. — [Park HS et al. (Wax lab), "Characterizing stored red blood cells using ultra-high throughput holographic cytometry", bioRxiv 2021, doi:10.1101/2021.04.29.442040](https://www.biorxiv.org/content/10.1101/2021.04.29.442040.full.pdf)
- DHM recorded morphology and membrane fluctuations over 42 days, with donor-dependent severity of change. — Blood Transfusion 2017 multi-parametric ageing markers study (via [PMC5448830](https://pmc.ncbi.nlm.nih.gov/articles/PMC5448830))
- A review of AI-driven DHM for label-free analysis: DHM gives morphology, refractive index and dynamics and has been "successfully applied to RBC analysis". — [Moon & Javidi, Biomed Opt Express 2026 (17:5, 2349)](https://scholar.dgist.ac.kr/bitstream/20.500.11750/60413/2/boe_17_5_2349.pdf)
- ODT plus interpretable ML (vision transformer, Tomocube TomoAnalysis segmentation) separated normal, ring-infected and gametocyte-infected RBCs by 3D morphological and refractive-index descriptors. — [ACS Chem Biomed Imaging 2026, doi:10.1021/cbmi.6c00102](https://doi.org/10.1021/cbmi.6c00102)
- KAIST common-path diffraction optical tomography (cDOT) profiles single-RBC morphology, chemistry (Hb) and mechanics. — [Kim Y. et al., "Profiling individual human red blood cells using common-path diffraction optical tomography", Sci Rep 2014 (foundational)](https://www.researchgate.net/publication/267044875_Profiling_individual_human_red_blood_cells_using_common-path_diffraction_optical_tomography)
- 3D confocal plus spherical-harmonics descriptors (544-dim, rotation-invariant) were used for fine surface detail of fixed RBCs. — [Simionato et al. 2021, PLoS Comput Biol 17:e1008934, doi:10.1371/journal.pcbi.1008934](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008934)
- Can partial or 2D views stand in for 3D? A multi-fidelity neural network reconstructs 3D shapes of normal and diseased RBCs from partial observations. — [arXiv 2511.14962 (2025)](https://arxiv.org/pdf/2511.14962)
- Imaging flow cytometry (brightfield, label-free) with deep learning was applied to over 1 million stored-RBC images. — [Doan 2020 PNAS](https://ui.adsabs.harvard.edu/abs/2020PNAS..11721381D/abstract)
- Commercial systems named in sources: Tomocube (ODT, HT-series) — [cbmi.6c00102](https://doi.org/10.1021/cbmi.6c00102). Amnis ImageStream (IFC) was used by Doan/Pinto (not verified this session from the text). Lyncée Tec DHM and Phasics were not verified this session.

### Inferences
- For subtle shifts along the SDE axis, the most informative 3D quantities are sphericity or surface-to-volume ratio and the thickness profile (central dimple depth). In 2D brightfield, projected area, diameter, contour roughness (crenation) and the central-pallor intensity profile serve as proxies. Diameter alone is a weak, overlapping proxy (Piety 2015 diameters).
- In 2D brightfield, stomatocytes and discocytes and the spherocyte endpoint are the hardest to separate, because they differ mainly in the third dimension. That makes this region the expected weak spot of a 2D continuous score.

### Gaps
- AFM-specific RBC morphology quantification since 2015 was not searched.
- I found no head-to-head study that validates 2D brightfield shape scores against ODT or QPI 3D ground truth on the same cells. arXiv 2511.14962 is the closest.
- Dry mass via specific refractive increment for stored RBCs was not retrieved with a citation.

## 3. Deep learning: supervised SDE classification, continuous regression, unsupervised/self-supervised — discrete morphotypes or a continuum?

### Takeaway
The strongest evidence comes from Simionato et al. (2021) and Doan et al. (2020). Simionato et al. explicitly model SDE shapes as a continuous regression scale from −1 to +1 and report transition shapes between "pseudodiscrete" classes. Doan et al. trained a network only on storage time and found a chronological progression in the feature space, not discrete clusters, which predicted hemolysis better than expert classes. Discrete classes still work for qualitatively distinct pathological shapes (acanthocytes, keratocytes, sickle cells). I found no RBC study using contrastive or self-supervised learning that reports discrete morphotypes in the SDE series.

### Cited Findings
- Simionato et al. 2021: a two-stage network. Stage 1 classifies 7 types: SDE, knizocyte, keratocyte, acanthocyte, multilobate, clusters, unknown (below 75% confidence). Stage 2 regresses SDE cells onto a linear scale from −1 (spherocyte) through 0 (discocyte) to +1 (echinocyte). The authors write "we assumed that the shape transformation occurs in a continuous manner" and report "extra transition shapes" between pseudodiscrete classes. Agreement with manual labels was 78–100%. — [Simionato et al. 2021, PLoS Comput Biol 17(5):e1008934](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008934)
- Simionato 2021 training data were made by osmotic titration (0.4–2.5% NaCl, then glutaraldehyde fixation), which deliberately sweeps the continuum. Fixation at 0.1% vs 1% glutaraldehyde gave comparable profiles at 800 or more cells per sample, and shape profiles were linked to the hereditary spherocytosis mutation. — [Simionato 2021](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008934)
- Kihm, Kaestner, Wagner, Quint 2018 classified RBC shapes in microfluidic flow (croissant and slipper shapes) with an outlier-tolerant CNN. — [Kihm et al. 2018, PLoS Comput Biol 14:e1006278, doi:10.1371/journal.pcbi.1006278](https://journals.plos.org/ploscompbiol/article?id=10.1371%2Fjournal.pcbi.1006278)
- Doan et al. 2020 (weak supervision): a network trained to predict storage age from more than 1 million IFC brightfield images, with no human shape labels. Its feature space "revealed a chronological progression of morphological changes" that predicted hemolysis better than expert classification and allowed prediction of expiry. Single-cell age prediction itself was "not particularly accurate", which fits overlapping populations along a continuum. — [Doan et al. 2020, PNAS](https://ui.adsabs.harvard.edu/abs/2020PNAS..11721381D/abstract); [CBS summary](https://www.blood.ca/en/hospital-services/transfusion-practice/research-units/machine-learning-throws-away-buckets-better)
- RedTell (Sadafi, Bordukova, … Bogdanova, Marr 2023): Mask R-CNN segmentation, more than 130 hand-crafted features per cell, and interpretable decision-tree classifiers with few annotations. Case studies include E/D/S classification and sickle-cell detection. Code: github.com/marrlab/redtell (MIT). — [Sadafi et al. 2023, Front Physiol 14:1058720, doi:10.3389/fphys.2023.1058720](https://www.frontiersin.org/articles/10.3389/fphys.2023.1058720)
- Routt et al. 2023: supervised deep ensemble, about 98% on stored-RBC SDE classes (see section 1). — [Sci Rep 2023](https://www.nature.com/articles/s41598-023-30214-w)
- Unsupervised clustering in Kendall shape space of RBC contours: kernel k-means performed best (2D contours; healthy vs sickle and others). — [Classification of RBCs in the Kendall space of reflection shapes, Math Comput Appl 29(6):122, 2024](https://www.mdpi.com/2297-8747/29/6/122)
- Geometric shape-space distances for healthy and sickled RBCs as closed planar curves. — [arXiv 2601.12928 (2026)](https://arxiv.org/html/2601.12928)
- Self-supervised contrastive RBC learning (SLRBC) improved RBC-type discrimination and classification on a public dataset. It is aimed at classification and does not test discreteness. — [Leng & Lee, SPIE Proc 13413, 2025, doi:10.1117/12.3047367](https://www.spiedigitallibrary.org/conference-proceedings-of-spie/13413/1341313/SLRBC--self-supervised-learning-for-red-blood-cell-segmentation/10.1117/12.3047367.full)
- Methods background: for cell-shape analysis, VAE-GAN latent spaces captured shape variation comparable to PCA but more compactly. — [bioRxiv 2020.06.26.174474](https://www.biorxiv.org/content/10.1101/2020.06.26.174474.full.pdf)
- Thin-film Giemsa smears: deep learning predicts biophysical RBC properties (continuous targets) from routine smears. — [Heliyon 2024, "Biophysical profiling of RBCs from thin-film blood smears using deep learning"](https://www.cell.com/heliyon/fulltext/S2405-8440(24)11307-2)

### Inferences
- The convergent picture: the SDE series is a continuum, a one-dimensional manifold with possibly a second branch toward spherocytes. Discrete labels are bins on it. Genuinely discrete morphotypes are the pathological or non-SDE shapes (acanthocyte, keratocyte, knizocyte, sickle, schistocyte). A practical design follows from this: a classifier for the "other" shapes plus a regression or ordinal score for the SDE axis, as in Simionato 2021.
- Weak supervision on a known continuous covariate (storage time, osmolarity, drug dose) is an effective way to learn a continuous shape axis without arbitrary class labels.

### Gaps
- I did not find an "Erythrocyte shape space" paper by Recktenwald or Kaestner with unsupervised embeddings that explicitly tests for clusters versus a continuum. This needs a targeted search (Recktenwald, Kaestner, Wagner on "shape space", UMAP, autoencoder).
- Elsafty et al. 2024 was not retrieved this session.
- No RBC single-cell morphology atlas (CellProfiler- or DINO-style) was found.

## 4. Inter-lab and batch variability in automated RBC morphology and correction methods

### Takeaway
Direct multi-lab quantification of RBC-morphology batch effects is scarce. Most evidence comes from domain shift (stain, scanner, microscope) in blood-cell ML, handled by stain normalization, domain-alignment or generalization methods, and generative classifiers. Donor-to-donor variation in storage-lesion severity is documented. Doan et al. explicitly flag multi-site, multi-protocol and multi-instrument validation as still needed.

### Cited Findings
- Doan 2020 authors state that use would need "further training and clinical testing across multiple sites, protocols, and instruments". The summary says broader generalization requires "training on a greater variety of images". — [Doan 2020](https://ui.adsabs.harvard.edu/abs/2020PNAS..11721381D/abstract); [CBS](https://www.blood.ca/en/hospital-services/transfusion-practice/research-units/machine-learning-throws-away-buckets-better)
- RBC smears: a study of stain and scan normalization measured the domain shift from multiple scanners, staining protocols and imaging conditions and used a DL module to remove staining variation. — ["Normalization of Stain and Scan Distortions for RBC Analysis on Manually Prepared Smears Using Deep Learning" (ResearchGate, 2025)](https://www.researchgate.net/publication/397532942_Normalization_of_Stain_and_Scan_Distortions_for_Red_Blood_Cell_Analysis_on_Manually_Prepared_Smears_Using_Deep_Learning)
- CytoDiffusion (generative classifier) was tested on held-out sets from different microscope, camera and stain. The authors argue that ResNet classifiers generalize poorly under domain shift, partly because of batch normalization. — [Deep generative classification of blood cell morphology, Nat Mach Intell 2025, doi:10.1038/s42256-025-01122-7](https://www.nature.com/articles/s42256-025-01122-7)
- Stain-aware domain alignment for multi-lab blood-cell images. — [arXiv 2412.02976](https://arxiv.org/pdf/2412.02976)
- Stain normalization comparison (Reinhard, Macenko, GAN-based) on malaria smears from 5 hospitals. — [arXiv 2510.06592](https://arxiv.org/pdf/2510.06592)
- Severity of storage morphology change differs among donors. — DHM study, Blood Transfus 2017 ([PMC5448830](https://pmc.ncbi.nlm.nih.gov/articles/PMC5448830))
- Preparation itself creates artefactual shapes. Shear in microfluidics induces reversible stomatocytes, and a robust index must exclude them. — [Karger TMH lesion-index study](https://karger.com/tmh/article/52/3/190/911897/Unbiased-Morphometric-Assessment-of-Red-Blood-Cell)
- Fixation concentration (0.1% vs 1% glutaraldehyde) gave comparable 3D shape profiles in one donor comparison. — [Simionato 2021](https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1008934)

### Inferences
- For a continuous per-cell score across preparation days, practical corrections include: (a) intensity and illumination normalization before feature extraction; (b) including a reference or control sample per day and expressing scores relative to it (day-wise centering or anchoring); (c) mixed-effects models with day or batch as a random effect; (d) reporting score distributions, not only means. These are standard practices. No RBC-specific validation of them was found in this session.

### Gaps
- No ICSH or EQA-type multi-lab study of automated RBC shape scoring (e.g. CellaVision RBC module inter-site agreement) was retrieved.
- No RBC paper applying explicit batch-integration methods (ComBat, Harmony, adversarial domain removal) to morphology embeddings was found.
