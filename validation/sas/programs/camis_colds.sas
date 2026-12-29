/* camis_colds. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data camis_colds;
  do first='yes','no';
  do second='yes','no';
  input count @@;
  output; end; end;
datalines;
212 144 256 707
;
%start(camis_colds)
%keep(McNemarsTest KappaStatistics SimpleKappa Kappa)
proc freq data=camis_colds order=data;
  tables first*second / agree;
  weight count;
run;
%done()
%show
