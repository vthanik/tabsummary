/* freq_cochran_q. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data freq_cochran_q;
  input drug_a $ drug_b $ drug_c $ count @@;
datalines;
F F F 6 U F F 2 F F U 16 U F U 4 F U F 2 U U F 6 F U U 4 U U U 6
;
%start(freq_cochran_q)
%keep(McNemarsTest KappaStatistics SimpleKappa CochransQ)
proc freq data=freq_cochran_q;
  tables drug_a*drug_b*drug_c / agree noprint;
  weight count;
run;
%done()
%keep(OneWayFreqs)
proc freq data=freq_cochran_q;
  tables drug_a drug_c;
  weight count;
run;
%done(one way)
%show
