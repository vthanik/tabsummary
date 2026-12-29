/* approval_mcnemar. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data approval_mcnemar;
  do second='A','B';
  do first='A','B';
  input count @@;
  output; end; end;
datalines;
794 86 150 570
;
%start(approval_mcnemar)
%keep(McNemarsTest)
proc freq data=approval_mcnemar;
  tables first*second / agree;
  weight count;
run;
%done()
%show
