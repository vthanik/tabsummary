/* npar1way_hodges_lehmann. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data npar1way_exact;
  input stimulant time @@;
datalines;
1 1.94 1 1.94 1 2.92 1 2.92 1 2.92 1 2.92 1 3.27 1 3.27 1 3.27 1 3.27 1 3.70 1 3.70 1 3.74 2 3.27 2 3.27 2 3.27 2 3.70 2 3.70 2 3.74
;
data npar1way_hodges_lehmann;
  set npar1way_exact;
run;
%start(npar1way_hodges_lehmann)
%keep(HodgesLehmann)
proc npar1way data=npar1way_hodges_lehmann hl(refclass='1') alpha=.02;
  class stimulant;
  var time;
  exact hl;
run;
%done()
%show
