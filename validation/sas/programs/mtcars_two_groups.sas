/* mtcars_two_groups. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data mtcars_two_groups;
  input mpg am @@;
datalines;
21 1 21 1 22.8 1 21.4 0 18.7 0 18.1 0 14.3 0 24.4 0 22.8 0 19.2 0 17.8 0 16.4 0 17.3 0 15.2 0 10.4 0 10.4 0 14.7 0 32.4 1 30.4 1 33.9 1 21.5 0 15.5 0 15.2 0 13.3 0 19.2 0 27.3 1 26 1 30.4 1 15.8 1 19.7 1 15 1 21.4 1
;
%start(mtcars_two_groups)
%keep(TTests ConfLimits Equality)
proc ttest data=mtcars_two_groups;
  class am;
  var mpg;
run;
%done()
%keep(WilcoxonTest WilcoxonScores)
proc npar1way data=mtcars_two_groups wilcoxon;
  class am;
  var mpg;
run;
%done(ranks)
%show
