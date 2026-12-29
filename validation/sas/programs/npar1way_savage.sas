/* npar1way_savage. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data npar1way_savage;
  input treatment days @@;
datalines;
1 1 1 1 1 3 1 3 1 4 2 3 2 4 2 4 2 4 2 15 3 4 3 4 3 10 3 10 3 26
;
%start(npar1way_savage)
%keep(SavageScores SavageAnalysis SavageTest)
proc npar1way data=npar1way_savage savage;
  class treatment;
  var days;
  exact savage;
run;
%done()
%show
