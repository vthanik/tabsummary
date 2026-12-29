/* glm_ancova. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data glm_ancova;
  length drug $1;
  input drug before after @@;
datalines;
A 11 6 A 8 0 A 5 2 A 14 8 A 19 11 A 6 4 A 10 13 A 6 1 A 11 8 A 3 0 D 6 0 D 6 2 D 7 3 D 8 1 D 18 18 D 8 4 D 19 14 D 8 9 D 5 1 D 15 9 F 16 13 F 13 10 F 11 18 F 9 5 F 21 23 F 16 12 F 12 5 F 12 16 F 7 1 F 12 20
;
%start(glm_ancova)
%keep(OverallANOVA FitStatistics ModelANOVA ParameterEstimates LSMeans Diff)
proc glm data=glm_ancova;
  class drug;
  model after=drug before / solution ss3;
  lsmeans drug / stderr pdiff;
run;
quit;
%done()
%show
