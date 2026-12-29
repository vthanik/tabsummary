/* run_heart_cholesterol. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. The data come with SAS. */
%let ex=run_heart_cholesterol;
ods exclude all;
%keep(Moments BasicMeasures TestsForLocation Quantiles ExtremeObs MissingValues)
proc univariate data=sashelp.heart;
  var cholesterol;
run;
%done()
%show
