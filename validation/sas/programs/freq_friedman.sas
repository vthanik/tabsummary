/* freq_friedman. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_friedman;
  length emotion $8;
  do subject=1 to 8;
  do emotion='fear','joy','sadness','calmness';
  input value @@;
  output; end; end;
datalines;
23.1 22.7 22.5 22.6 57.6 53.2 53.7 53.1 10.5 9.7 10.8 8.3 23.6 19.6 21.1 21.6 11.9 13.8 13.7 13.3 54.6 47.1 39.2 37.0 21.0 13.6 13.7 14.8 20.3 23.6 16.3 14.8
;
%start(freq_friedman)
%keep(CMH)
proc freq data=freq_friedman;
  tables subject*emotion*value / cmh2 scores=rank noprint;
run;
%done()
%keep(CMH)
proc freq data=freq_friedman;
  tables emotion*value / cmh2 scores=rank noprint;
run;
%done(without strata)
%show
