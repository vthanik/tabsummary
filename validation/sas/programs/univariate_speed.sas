/* univariate_speed. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data univariate_speed;
  do speed=66 to 85;
  input count @@;
  output; end;
datalines;
2 3 2 1 3 6 8 9 10 13 12 14 6 2 0 0 1 1 0 1
;
%start(univariate_speed)
%keep(Moments)
proc univariate data=univariate_speed;
  var speed;
  freq count;
run;
%done()
%show
