/* means_grades. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data means_grades;
  input status year score @@;
datalines;
2 97 90 1 98 92 2 98 81 1 97 85 1 98 89 1 97 78 2 97 82 1 98 84 2 97 88 1 97 91
;
%start(means_grades)
%keep(Summary)
proc means data=means_grades n mean std min max;
  class status year;
  types () status*year;
  var score;
run;
%done()
%show
