/* tuna_correlation. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data tuna_correlation;
  input lightness score @@;
datalines;
44.4 2.6 45.9 3.1 41.9 2.5 53.3 5 44.7 3.6 44.1 4 50.7 5.2 45.2 2.8 60.1 3.8
;
%start(tuna_correlation)
%keep(PearsonCorr SpearmanCorr KendallCorr FisherPearsonCorr)
proc corr data=tuna_correlation pearson spearman kendall fisher(biasadj=no);
  var lightness;
  with score;
run;
%done()
%show
