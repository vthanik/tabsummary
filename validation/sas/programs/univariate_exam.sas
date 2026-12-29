/* univariate_exam. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data univariate_exam;
  input score @@;
datalines;
81 97 78 99 77 81 84 86 86 97 85 86 94 76 75 42 91 90 88 86 97 97 89 69 72 82 83 81 80 81
;
%start(univariate_exam)
%keep(BasicMeasures Modes)
proc univariate data=univariate_exam modes;
  var score;
run;
%done()
%show
