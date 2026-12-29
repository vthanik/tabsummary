/* freq_migraine. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_migraine;
  do gender='female','male';
  do treatment='Active ','Placebo';
  do response='Better','Same';
  input count @@;
  output; end; end; end;
datalines;
16 11 5 20 12 16 7 19
;
%start(freq_migraine)
%keep(CMH CommonRelRisks CommonOddsRatios BreslowDayTest)
proc freq data=freq_migraine;
  tables gender*treatment*response / cmh noprint;
  weight count;
run;
%done()
%show
