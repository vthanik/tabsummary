/* freq_kappa. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_kappa;
  length first second $8;
  do first='terrible','poor','marginal','clear';
  do second='terrible','poor','marginal','clear';
  input count @@;
  output; end; end;
datalines;
10 4 1 0 5 10 12 2 2 4 12 5 0 2 6 13
;
%start(freq_kappa)
%keep(KappaStatistics SimpleKappa WeightedKappa SimpleKappaTest KappaTests)
proc freq data=freq_kappa order=data;
  tables first*second / agree noprint;
  test kappa;
  weight count;
run;
%done()
%show
