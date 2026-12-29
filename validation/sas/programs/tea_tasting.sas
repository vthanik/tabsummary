/* tea_tasting. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data tea_tasting;
  do guess=1,2;
  do truth=1,2;
  input count @@;
  output; end; end;
datalines;
3 1 1 3
;
%start(tea_tasting)
%keep(FishersExact)
proc freq data=tea_tasting;
  tables guess*truth / fisher;
  weight count;
run;
%done()
%show
