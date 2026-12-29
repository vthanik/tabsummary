/* run_heart_tables. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. The data come with SAS. */
%let ex=run_heart_tables;
ods exclude all;
%keep(OneWayFreqs)
proc freq data=sashelp.heart;
  tables smoking_status;
run;
%done(one way)
%keep(CrossTabFreqs)
proc freq data=sashelp.heart;
  tables sex*smoking_status;
run;
%done(two way)
%show
