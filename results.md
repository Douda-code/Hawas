=== Dataset Statistics ===

Total: 13214 examples (10598 train / 1308 dev / 1308 test)

By language:
  ar            5393  (40.8%)
  fr            3488  (26.4%)
  dz_ar         2119  (16.0%)
  dz_lat        1328  (10.0%)
  dz_codesw      841  (6.4%)
  dz              45  (0.3%)

By source:
  synthetic           5143  (38.9%)
  elnerdz             4995  (37.8%)
  youtube             1788  (13.5%)
  augmented            682  (5.2%)
  wikipedia            341  (2.6%)
  negative             140  (1.1%)
  wikivoyage            67  (0.5%)
  synthetic_multi       34  (0.3%)
  catalog_desc          24  (0.2%)

Entity mentions by label:
  WILAYA    7934  (29.4%)
  SITE      7469  (27.7%)
  TYPE      7113  (26.4%)
  ATTR      2243  (8.3%)
  PERIOD    2212  (8.2%)

Negative examples (no entities): 140

=== TRAIN (10598 rows) ===
  Real (non-synth-like): 5711 (53.9%) | Negatives: 114 (1.1%)
  Top sources: synthetic:4169, elnerdz:3972, youtube:1417, augmented:553, wikipedia:268, negative:114
  Mentions: ATTR:1763, PERIOD:1772, SITE:6044, TYPE:5673, WILAYA:6393

=== DEV (1308 rows) ===
  Real (non-synth-like): 742 (56.7%) | Negatives: 13 (1.0%)
  Top sources: elnerdz:513, synthetic:485, youtube:185, augmented:65, wikipedia:37, negative:13
  Mentions: ATTR:234, PERIOD:232, SITE:715, TYPE:719, WILAYA:762

=== TEST (1308 rows) ===
  Real (non-synth-like): 738 (56.4%) | Negatives: 13 (1.0%)
  Top sources: elnerdz:510, synthetic:489, youtube:186, augmented:64, wikipedia:36, negative:13
  Mentions: ATTR:246, PERIOD:208, SITE:710, TYPE:721, WILAYA:779

=== Mention imbalance (all splits) ===
  Total mentions: 26971 | labels: ['ATTR', 'PERIOD', 'SITE', 'TYPE', 'WILAYA']
  ATTR      2243  vs uniform×0.42
  PERIOD    2212  vs uniform×0.41
  SITE      7469  vs uniform×1.38
  TYPE      7113  vs uniform×1.32
  WILAYA    7934  vs uniform×1.47
  Hint class_weight (max=1, rare labels ↑): {'ATTR': 0.986, 'PERIOD': 1.0, 'SITE': 0.296, 'TYPE': 0.311, 'WILAYA': 0.279}
  ATTR: real mentions 144 (6.4%) | synth-like 2099 (93.6%)
  PERIOD: real mentions 526 (23.8%) | synth-like 1686 (76.2%)

=== Span integrity ===
  train: broken=0 overlap_pairs=0
  dev: broken=0 overlap_pairs=0
  test: broken=0 overlap_pairs=0

=== Exact duplicate texts across splits (should be 0) ===
  train∩dev: 3 | train∩test: 0 | dev∩test: 1

=== Entities with stripped length < 3 (watch ATTR/TYPE noise) ===

=== Text length (chars) ===
  min=15 max=759 median=56 p90=107 p99=238
  examples with len(text) > 512 (windowing at inference): 8

=== Arabic character density (rough) ===
  median Arabic char ratio: 0.783 | p90: 0.846

=== Entities per example ===
  mean=2.04 | 0-ents: 140 | 1: 5710 | 2+: 7364

=== Same surface as ATTR and TYPE (schema / lexicon overlap): 12 ===
  'غابة'
  'شلال'
  'بحيرة'
  'forêt'
  'منارة'
  'grotte'
  'canyon'
  'falaise'
  'rempart'
  'cascade'
  'thermes'
  'minaret'

=== Sample: longest texts (first 3) ===
759 | ولاية سوق اهراس عاصمتها مدينة سوق اهراس (بتيفيناغ:), هي ولاية جزائرية تلقب بسوق الاسود لان الولاية في السابق كانت الاسود ...
666 | L'Algérie compte actuellement 11 parcs nationaux où non seulement faune et flore sont protégées, mais aussi les sites sp ...
653 | ولاية الطارف الواقعة باقصى شمال شرق الجزائر والمجاورة عنابة التي كانت تابعة لها لغاية يناير 1984 اصبحت ولاية رقم (36), ت …

=== Top label pairs in same example (undirected) ===
  SITE+WILAYA: 5528
  TYPE+WILAYA: 2710
  SITE+TYPE: 2674
  PERIOD+SITE: 1739
  ATTR+SITE: 1730
  ATTR+WILAYA: 1486
  PERIOD+WILAYA: 1447
  PERIOD+TYPE: 1210
  ATTR+TYPE: 552
  ATTR+PERIOD: 360

=== ATTR / PERIOD without SITE or WILAYA in same example ===
  ATTR-only-context rows: 82 / 1859 with ATTR
  PERIOD-only-context rows: 344 / 2155 with PERIOD

=== Mentions by source (rows) × label (ATTR, PERIOD, SITE) ===
  synthetic           ATTR=1912  PERIOD=1475  SITE=5155  total=15391
  elnerdz             ATTR=  80  PERIOD= 233  SITE= 830  total=5749
  youtube             ATTR=  42  PERIOD= 226  SITE= 493  total=2668
  augmented           ATTR= 182  PERIOD= 197  SITE= 682  total=1967
  wikipedia           ATTR=  18  PERIOD=  58  SITE= 191  total=869
  wikivoyage          ATTR=   4  PERIOD=   9  SITE=  18  total=119
  catalog_desc        ATTR=   5  PERIOD=  14  SITE=  32  total=106
  synthetic_multi     ATTR=   0  PERIOD=   0  SITE=  68  total=102

=== clean_text vs corpus JSONL ===
  Examples where clean(text) != text: 0 / 13214
  Examples where at least one entity word not found in cleaned text: 0
  (No lost entity surfaces in spot check — good.)

### Recommandations (heuristiques)

- Doublons texte train∩dev/test (3, 0) → dédupliquer avant split ou vérifier export Kaggle.


=== Test Results (all) ===

  Overall F1:        0.9694
  Overall Precision: 0.9603
  Overall Recall:    0.9788
  Overall Accuracy:  0.9899

  Per-Entity F1:

  SITE      F1=0.9661  P=0.9497  R=0.9831  (n=710)
  WILAYA    F1=0.9680  P=0.9618  R=0.9742  (n=776)
  TYPE      F1=0.9745  P=0.9658  R=0.9833  (n=719)
  PERIOD    F1=0.9856  P=0.9810  R=0.9904  (n=208)
  ATTR      F1=0.9542  P=0.9522  R=0.9563  (n=229)

Real test examples:      738
Synthetic test examples: 570
Map: 100%
 738/738 [00:00<00:00, 3100.09 examples/s]

=== Real Data Only ===

  Overall F1:        0.9291
  Overall Precision: 0.9083
  Overall Recall:    0.9510
  Overall Accuracy:  0.9817

  Per-Entity F1:

  SITE      F1=0.8671  P=0.8012  R=0.9448  (n=145)
  WILAYA    F1=0.9180  P=0.9032  R=0.9333  (n=270)
  TYPE      F1=0.9656  P=0.9546  R=0.9768  (n=474)
  PERIOD    F1=0.9515  P=0.9245  R=0.9800  (n=50)
  ATTR      F1=0.7792  P=0.8108  R=0.7500  (n=40)
Map: 100%
 570/570 [00:00<00:00, 2555.64 examples/s]

=== Synthetic Data Only ===

  Overall F1:        0.9937
  Overall Precision: 0.9922
  Overall Recall:    0.9952
  Overall Accuracy:  0.9980

  Per-Entity F1:

  SITE      F1=0.9938  P=0.9947  R=0.9929  (n=565)
  WILAYA    F1=0.9951  P=0.9941  R=0.9960  (n=506)
  TYPE      F1=0.9919  P=0.9879  R=0.9959  (n=245)
  PERIOD    F1=0.9968  P=1.0000  R=0.9937  (n=158)
  ATTR      F1=0.9895  P=0.9793  R=1.0000  (n=189)

=== Real vs Synthetic Gap ===
  Real F1:      0.9291
  Synthetic F1: 0.9937
  Gap:          -0.0646

                     Real   Synthetic       Gap
----------------------------------------------
  SITE             0.8671      0.9938   -0.1267
  WILAYA           0.9180      0.9951   -0.0770
  TYPE             0.9656      0.9919   -0.0263
  PERIOD           0.9515      0.9968   -0.0454
  ATTR             0.7792      0.9895   -0.2103

=== Per-Label Error Analysis ===

Label        TP     FP     FN   Precision    Recall      F1
------------------------------------------------------------
SITE        670     65     40      0.9116    0.9437  0.9273
WILAYA      748     38     31      0.9517    0.9602  0.9559
TYPE        671     61     50      0.9167    0.9307  0.9236
PERIOD      206      4      2      0.9810    0.9904  0.9856
ATTR        209     21     37      0.9087    0.8496  0.8782

=== False Negatives (missed by model) & False Positives (hallucinated) ===

── SITE ──
  MISSED (40 total):
    'Tiddis'  in: "On a fait Tiddis Constantine, un site archéologique de l'époque romain - khatra,..."
    'حديقة التجارب الحامة'  in: "صحاب ركبوا لحديقة التجارب الحامة في الجزائر وصوروا حوايج ممتازة...."
    'القصبة'  in: "االقصبة تزورها الناس الثقافة كاين..."
    'سيدي فرج'  in: "روحنا لسيدي فرج في الجزائر, واعرة بزاف...."
    'زرالدة'  in: "صحاب ركبوا لزرالدة في الجزائر وصوروا حوايج خطيرة...."
  HALLUCINATED (65 total):
    'Tiddis Constantine'  in: "On a fait Tiddis Constantine, un site archéologique de l'époque romain - khatra,..."
    'جسر قسنطينة'  in: "زرنا بلاصة تاريخية ف بلدية جسر قسنطينة..."
    'قة التجارب الحامة'  in: "صحاب ركبوا لحديقة التجارب الحامة في الجزائر وصوروا حوايج ممتازة...."
    'Sidi M'hamed'  in: "kanou k3rdou film f zaouïa de Sidi M'hamed..."
    'cas'  in: "La casbat d Alger construite par l Amazight🇩🇿 _Bologhine Ibn _Ziri = dzeir =djaz..."

── WILAYA ──
  MISSED (31 total):
    'Constantine'  in: "On a fait Tiddis Constantine, un site archéologique de l'époque romain - khatra,..."
    'قسنطينة'  in: "زرنا بلاصة تاريخية ف بلدية جسر قسنطينة..."
    'تيبازة'  in: "ما تقدرش تروح لتيبازة وما تزورش تيبازة...."
    'الجزائر'  in: "اللي حاب يسافر لالجزائر لازم يشوف حديقة التجارب الحامة, فيها مسلة...."
    'النعامة'  in: "كتعرف بلاصة سميتها النعامة..."
  HALLUCINATED (38 total):
    'الجزائر'  in: "السياحة هي احسن استثمار في الجزائر...."
    'بازة'  in: "ما تقدرش تروح لتيبازة وما تزورش تيبازة...."
    'الجزائر'  in: "اثار هيبون من احسن موقع اثري في الجزائر, كاين في عنابة...."
    'جزائر'  in: "اللي حاب يسافر لالجزائر لازم يشوف حديقة التجارب الحامة, فيها مسلة...."
    'ياف'  in: "زرنا متحف ف مطار قسنطينة - محمد بوضياف فيه اثار قديمة..."

── TYPE ──
  MISSED (50 total):
    'معرض'  in: "شاركنا فمعرض من تنظيم جامعة فرحات عباس-سطيف..."
    'معرض'  in: "شاركنا فمعرض من تنظيم شركة لوكهيد مارتين..."
    'معرض'  in: "مشيت ل مستشفى مصطفى باشا نخدم فمعرض..."
    'معرض'  in: "مشيت ل حسناوه نخدم فمعرض..."
    'jardin'  in: "Le jardin d' essai est situé à Alger et non Blida 🤨..."
  HALLUCINATED (61 total):
    'forte'  in: "Cirta considérée comme la place la plus forte du monde construite par Massinissa..."
    'رض'  in: "شاركنا فمعرض من تنظيم جامعة فرحات عباس-سطيف..."
    'رض'  in: "شاركنا فمعرض من تنظيم شركة لوكهيد مارتين..."
    'bat'  in: "La casbat d Alger construite par l Amazight🇩🇿 _Bologhine Ibn _Ziri = dzeir =djaz..."
    'رض'  in: "مشيت ل مستشفى مصطفى باشا نخدم فمعرض..."

── PERIOD ──
  MISSED (2 total):
    'ibadite'  in: "Pentapole du M'Zab, wilaya de Ghardaïa. Les cinq villes fortifiées du M'Zab : Gh..."
    'basilique'  in: "Pas de basilique à Tipaza, mais des temples...."
  HALLUCINATED (4 total):
    'frança'  in: "Il faut que notre gouvernement donne bcp d'importance à ce patrimoine en le réha..."
    'numirica'  in: "Tipasa is bacca where God made his first temple in the history " mausuleum of Ma..."
    'نوميدية'  in: "تيديس (باللاتينية: Castellum Tidditanorum) هي مدينة اثرية نوميدية تقع في بلدية ب..."
    'française'  in: "je suis française et ce fut ma manière de faire savoir que je n'étais pas d'acco..."

── ATTR ──
  MISSED (37 total):
    'نافورة'  in: "متحف سطيف هو متحف تاريخي في ولاية سطيف, يشتهر بـنافورة...."
    'ضريح'  in: "ابرز ما في لمباز: ساحة وضريح...."
    'Mausolée'  in: "J.C.) » sous le nom de « Mausolée royal de Maurétanie Césarienne » (critères (i)..."
    'نقوش'  in: "لنقوش من الذ الاكلات الجزائرية..."
    'شرفة'  in: "يتميز وادي مزاب في ولاية غرداية بـشرفة الرائعة...."
  HALLUCINATED (21 total):
    'يح'  in: "ابرز ما في لمباز: ساحة وضريح...."
    'نافورة'  in: "نافورة الحي خدامة من جديد...."
    'ssier'  in: "Le dossier du caftan marocain magnifique bravo bientôt notre inscription a l'une..."
    'يرة'  in: "ابرز ما في مسجد الامير عبد القادر بقسنطينة: سقف وبحيرة...."
    'در'  in: "شاهدوا منارة ومنحدر في موقع اثري سدراتة بولاية ورقلة...."

=== Dataset Quality Report ===

Synthetic ratio: 45.6%  (6023 / 13214)
Sources: {'elnerdz': 4995, 'synthetic': 5143, 'youtube': 1788, 'augmented': 682, 'negative': 140, 'wikipedia': 341, 'catalog_desc': 24, 'synthetic_multi': 34, 'wikivoyage': 67}

Avg entities per example by source:
  elnerdz               1.15
  synthetic             2.99
  youtube               1.49
  augmented             2.88
  negative              0.00
  wikipedia             2.55
  catalog_desc          4.42
  synthetic_multi       3.00
  wikivoyage            1.78

Entity label distribution by source:

  elnerdz:
    TYPE      4128  (71.8%)
    SITE       830  (14.4%)
    WILAYA     478  (8.3%)
    PERIOD     233  (4.1%)
    ATTR        80  (1.4%)

  synthetic:
    SITE      5155  (33.5%)
    WILAYA    4653  (30.2%)
    TYPE      2196  (14.3%)
    ATTR      1912  (12.4%)
    PERIOD    1475  (9.6%)

  youtube:
    WILAYA    1565  (58.7%)
    SITE       493  (18.5%)
    TYPE       342  (12.8%)
    PERIOD     226  (8.5%)
    ATTR        42  (1.6%)

  augmented:
    SITE       682  (34.7%)
    WILAYA     623  (31.7%)
    TYPE       283  (14.4%)
    PERIOD     197  (10.0%)
    ATTR       182  (9.3%)

  wikipedia:
    WILAYA     486  (55.9%)
    SITE       191  (22.0%)
    TYPE       116  (13.3%)
    PERIOD      58  (6.7%)
    ATTR        18  (2.1%)

  catalog_desc:
    SITE        32  (30.2%)
    WILAYA      30  (28.3%)
    TYPE        25  (23.6%)
    PERIOD      14  (13.2%)
    ATTR         5  (4.7%)

  synthetic_multi:
    SITE        68  (66.7%)
    WILAYA      34  (33.3%)

  wikivoyage:
    WILAYA      65  (54.6%)
    TYPE        23  (19.3%)
    SITE        18  (15.1%)
    PERIOD       9  (7.6%)
    ATTR         4  (3.4%)

=== Recommendations ===

ℹ️  Synthetic F1 (0.994) >> Real F1 (0.929)
   → Model over-fits to synthetic patterns.
   → Add more real annotated examples, especially for low-F1 labels.

Timgad est un site archéologique situé dans la wilaya de Batna....
  -> [('Timgad', 'SITE'), ('site archéologique', 'TYPE'), ('Batna', 'WILAYA')]

La Casbah d'Alger est un monument de l'époque ottoman....
  -> [('Casbah', 'SITE'), ('Alger', 'WILAYA'), ('monument', 'TYPE'), ('ottoman', 'PERIOD')]

زرنا طاسيلي ناجر في ولاية إليزي، موقع رائع من العصر ما قبل التاريخ....
  -> [('طاسيلي ناجر', 'SITE'), ('إليزي', 'WILAYA'), ('موقع', 'TYPE'), ('ما قبل التاريخ', 'PERIOD')]

جميلة في ولاية سطيف هو موقع أثري روماني مصنف في التراث العالمي....
  -> [('جميلة', 'SITE'), ('سطيف', 'WILAYA'), ('موقع أثري', 'TYPE'), ('روماني', 'PERIOD')]

روحنا لجميلة في سطيف، بزاف زوينة....
  -> [('يلة', 'SITE'), ('سطيف', 'WILAYA')]

والله تيبازة في تيبازة تستاهل الزيارة، خاصة الفسيفساء....
  -> [('تيبازة', 'SITE'), ('تيبازة', 'WILAYA'), ('فساء', 'ATTR')]

Ro7na l Casbah d'Alger f Alger, 7aja khatra....
  -> [("Casbah d'Alger", 'SITE'), ('Alger', 'WILAYA')]

Lazem tzourou Tassili f Illizi, fiha manadher 3ajiba....
  -> [('Tassili', 'SITE'), ('Illizi', 'WILAYA')]

J'ai visité Djémila f Sétif, c'est incroyable wallah....
  -> [('Djémila', 'SITE'), ('Sétif', 'WILAYA')]

Le site de Tipaza à Tipaza kayn des mosaïques incroyables....
  -> [('Tipaza', 'SITE'), ('Tipaza', 'WILAYA'), ('mosaïques', 'ATTR')]

Timgad is an archaeological site located in the wilaya of Batna....
  -> [('Timgad', 'SITE'), ('Batna', 'WILAYA')]

We visited the Casbah of Algiers in Alger, it was stunning....
  -> [('Casbah', 'SITE'), ('Alger', 'WILAYA')]