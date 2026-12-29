/* univariate_paired_scores. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data univariate_paired_scores;
  length student $10;
  input student pre post @@;
  d=post-pre;
datalines;
Capalleti 94 91 Dubose 51 65 Engles 95 97 Grant 63 75 Krupski 80 75 Lundsford 92 55 Mcbane 75 78 Mullen 89 82 Nguyen 79 76 Patel 71 77 Si 75 70 Tanaka 87 73
;
%start(univariate_paired_scores)
%keep(BasicMeasures TestsForLocation)
proc univariate data=univariate_paired_scores;
  var d;
run;
%done()
%show
