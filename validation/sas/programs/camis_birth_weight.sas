/* camis_birth_weight. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_birth_weight;
  length group $10;
  do group='non-smoker','smoker';
  do i=1 to ifn(group='smoker',14,15);
  input value @@;
  output; end; end;
  drop i;
datalines;
3.99 3.89 3.6 3.73 3.31 3.7 4.08 3.61 3.83 3.41 4.13 3.36 3.54 3.51 2.71
3.18 2.74 2.9 3.27 3.65 3.42 3.23 2.86 3.6 3.65 3.69 3.53 2.38 2.34
;
%start(camis_birth_weight)
%keep(WilcoxonScores WilcoxonTest KruskalWallisTest HodgesLehmann)
proc npar1way data=camis_birth_weight wilcoxon hl;
  class group;
  var value;
  exact wilcoxon hl;
run;
%done()
%keep(WilcoxonTest)
proc npar1way data=camis_birth_weight wilcoxon correct=no;
  class group;
  var value;
run;
%done(no correction)
%show
