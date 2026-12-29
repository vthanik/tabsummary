/* npar1way_edf. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data npar1way_arthritis;
  do treatment='Active ','Placebo';
  do response=5 to 1 by -1;
  input count @@;
  output; end; end;
datalines;
5 11 5 1 5 2 4 7 7 12
;
data npar1way_edf;
  set npar1way_arthritis;
run;
%start(npar1way_edf)
%keep(KolSmir2Stats KolSmirStats KSTest CVMStats CVMTest KuiperStats KuiperTest)
proc npar1way data=npar1way_edf edf;
  class treatment;
  var response;
  freq count;
run;
%done()
%show
