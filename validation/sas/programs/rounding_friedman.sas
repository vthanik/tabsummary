/* rounding_friedman. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data rounding_friedman;
  do player=1 to 22;
  do method=1 to 3;
  input seconds @@;
  output; end; end;
datalines;
5.4 5.5 5.55 5.85 5.7 5.75 5.2 5.6 5.5 5.55 5.5 5.4 5.9 5.85 5.7 5.45 5.55 5.6 5.4 5.4 5.35 5.45 5.5 5.35 5.25 5.15 5 5.85 5.8 5.7 5.25 5.2 5.1 5.65 5.55 5.45 5.6 5.35 5.45 5.05 5 4.95 5.5 5.5 5.4 5.45 5.55 5.5 5.55 5.55 5.35 5.45 5.5 5.55 5.5 5.45 5.25 5.65 5.6 5.4 5.7 5.65 5.55 6.3 6.3 6.25
;
%start(rounding_friedman)
%keep(CMH)
proc freq data=rounding_friedman;
  tables player*method*seconds / cmh2 scores=rank noprint;
run;
%done()
%show
