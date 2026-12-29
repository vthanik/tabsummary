/* admissions_cmh. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data admissions_cmh;
  do dept='A','B','C','D','E','F';
  do gender='Male ','Female';
  do admit='Admitted','Rejected';
  input count @@;
  output; end; end; end;
datalines;
512 313 89 19 353 207 17 8 120 205 202 391 138 279 131 244 53 138 94 299 22 351 24 317
;
%start(admissions_cmh)
%keep(CMH CommonRelRisks)
proc freq data=admissions_cmh order=data;
  tables dept*admit*gender / cmh noprint;
  weight count;
run;
%done()
%show
