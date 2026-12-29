/* camis_signed_rank_small. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_signed_rank_small;
  input id a b @@;
  d=a-b;
datalines;
1 143.67 153.316 2 163.082 170.576 3 153.393 168.599 4 153.082 142.358 5 146.72 141.193 6 150.668 147.204 7 148.613 133.504 8 153.478 141.291 9 153.412 131.31 10 158.247 125.984
11 149.614 164.198 12 173.939 159.107 13 165.729 135.533 14 145.813 159.743 15 143.944 153.506 16 152.307 126.745 17 141.311 162.417 18 176.453 134.898 19 143.44 136.321
;
%start(camis_signed_rank_small)
data _d;
  set camis_signed_rank_small;
  d=b-a;
run;
%keep(Moments BasicMeasures TestsForLocation Quantiles)
proc univariate data=_d;
  var d;
run;
%done()
%show
