/* glm_two_way. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data glm_two_way;
  do drug=1 to 4;
  do disease=1 to 3;
  do i=1 to 6;
  input y @@;
  output; end; end; end;
  drop i;
datalines;
42 44 36 13 19 22 33 . 26 . 33 21 31 -3 . 25 25 24 28 . 23 34 42 13 . 34 33 31 . 36 3 26 28 32 4 16 . . 1 29 . 19 . 11 9 7 1 -6 21 1 . 9 3 . 24 . 9 22 -2 15 27 12 12 -5 16 15 22 7 25 5 12 .
;
%start(glm_two_way)
%keep(NObs OverallANOVA FitStatistics ModelANOVA LSMeans Diff)
proc glm data=glm_two_way;
  class drug disease;
  model y=drug disease drug*disease / ss3;
  lsmeans drug / pdiff=all adjust=tukey;
run;
quit;
%done()
%show
