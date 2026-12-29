/* glm_unbalanced. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data glm_unbalanced;
  input a $ b $ y @@;
datalines;
A1 B1 12 A1 B1 14 A1 B2 11 A1 B2 9 A2 B1 20 A2 B1 18 A2 B2 17
;
%start(glm_unbalanced)
%keep(OverallANOVA FitStatistics ModelANOVA)
proc glm data=glm_unbalanced;
  class a b;
  model y=a b a*b;
run;
quit;
%done()
%show
