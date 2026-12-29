/* run_crossover. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_crossover;
  length subject $3 sequence $2 treatment $9;
  input subject sequence period treatment auc cmax;
  logauc=log(auc);
  logcmax=log(cmax);
datalines;
S01 RT 1 Reference 1125.6 125.1
S01 RT 2 Test 984 92.7
S02 TR 1 Test 666 76.2
S02 TR 2 Reference 520.6 56.4
S03 RT 1 Reference 550.7 61.4
S03 RT 2 Test 822.6 84.2
S04 TR 1 Test 673.7 79.2
S04 TR 2 Reference 616.6 70
S05 RT 1 Reference 786.9 82.1
S05 RT 2 Test 921.9 116.1
S06 TR 1 Test 727.3 82.7
S06 TR 2 Reference 711.9 87.8
S07 RT 1 Reference 619.4 76.2
S07 RT 2 Test 667.3 57.6
S08 TR 1 Test 915.3 110.4
S08 TR 2 Reference 633.5 62.4
S09 RT 1 Reference 655.5 77.7
S09 RT 2 Test 619.7 60.6
S10 TR 1 Test 848 94.3
S10 TR 2 Reference 829.8 94
S11 RT 1 Reference 1223.1 156.7
S11 RT 2 Test 1418.6 162.7
S12 TR 1 Test 798.4 78.3
S12 TR 2 Reference 760.9 109.7
S13 RT 1 Reference 849.9 93.3
S13 RT 2 Test 963.1 133.3
S14 TR 1 Test 1063.9 129.6
S14 TR 2 Reference 1394.8 156.9
S15 RT 1 Reference 733.4 108.1
S15 RT 2 Test 831.9 84.5
S16 TR 1 Test 1139.5 157.1
S16 TR 2 Reference 1068.8 119.8
S17 RT 1 Reference 1043.1 118.8
S17 RT 2 Test 989.8 92.7
S18 TR 1 Test 690.7 71.4
S18 TR 2 Reference 604.9 59.4
S19 RT 1 Reference 1017.7 111.1
S19 RT 2 Test 901.6 95.6
S20 TR 1 Test 894.9 105.7
S20 TR 2 Reference 1121.3 151.6
S21 RT 1 Reference 1043.6 108.8
S21 RT 2 Test 1070.2 114.4
S22 TR 1 Test 730.3 95.5
S22 TR 2 Reference 694.9 73.4
S23 RT 1 Reference 826.3 117.3
S23 RT 2 Test 969.6 124.8
S24 TR 1 Test 1282.1 144.3
S24 TR 2 Reference 926.7 95.5
;
%start(run_crossover)
%keep(LSMeans Diffs Tests3 CovParms)
proc mixed data=run_crossover;
  class subject period treatment;
  model logauc=subject period treatment;
  lsmeans treatment / cl diff alpha=0.1;
run;
%done(auc)
%keep(LSMeans Diffs Tests3 CovParms)
proc mixed data=run_crossover;
  class subject period treatment;
  model logcmax=subject period treatment;
  lsmeans treatment / cl diff alpha=0.1;
run;
%done(cmax)
%show
