/* run_strata. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data run_strata;
  do stratum=1 to 2;
  do arm=1 to 2;
  do event=1,0;
  input count @@;
  output; end; end; end;
datalines;
16 11 5 20 12 16 7 19
;
%start(run_strata)
%keep(CommonPdiff CommonPdiffTests CMH MantelFleiss CommonRelRisks EqualOddsRatios CommonOddsRatioCL CommonOddsRatioTest GailSimonTest BreslowDayTest)
proc freq data=run_strata order=data;
  weight count;
  tables stratum*arm*event / cmh(bdt mf gailsimon) commonriskdiff(cl=(mh mr newcombe newcombemr score) test=(mh mr score));
  exact eqor comor;
run;
%done()
%show
