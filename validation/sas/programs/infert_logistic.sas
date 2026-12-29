/* infert_logistic. Run in SAS 9.4 M9 (9.04.01M9P060525), SAS/STAT 15.4, on 29 December 2026.
   First run macros.sas in the same session. */
data infert_logistic;
  input k $ @@;
  case=input(char(k,1),1.);
  spontaneous=input(char(k,2),1.);
  induced=input(char(k,3),1.);
  stratum=ifn(_n_<84,_n_,ifn(_n_<157,_n_-83,ifn(_n_<166,_n_-82,_n_-165)));
  drop k;
datalines;
121 101 102 102 111 112 100 100 110 100 101 112 101 102 111 102 112 110 112 110 110 102 120 110 111 120 120 120 121 102 110 101 101 120 101 120 110 121 100 110 120 100 100 111 100 101 120 102 102 120 121 121 111 110 120 120 101 120 110 120 120 110 110 120 101 110 110 121 120 101 101 110 110 120 120 110 110 101 110 110 102 110 110
002 000 002 010 002 011 000 002 010 010 000 011 000 010 001 001 020 000 010 000 000 000 000 000 010 000 000 000 020 011 000 001 001 000 000 000 000 002 020 001 001 000 000 000 001 000 001 012 001 001 012 011 011 001 001 001 011 002 001 001 002 001 000 000 010 000 010 002 011 000 001 000 010 020 000 002 000 000 000 000 010 010
002 000 002 020 000 020 000 010 001 010 010 010 000 020 001 000 021 001 011 001 000 000 002 010 020 000 000 000 012 011 000 000 000 002 000 000 000 002 010 000 000 000 000 000 000 010 001 002 001 001 002 012 002 010 011 010 002 001 000 001 001 001 000 001 020 001 000 002 020 001 000 001 000 020 011 001 010 010 010 000 002 010 010
;
%start(infert_logistic)
%keep(ParameterEstimates)
proc logistic data=infert_logistic;
  model case(event='1')=spontaneous induced ;
run;
%done()
%keep(ParameterEstimates)
proc logistic data=infert_logistic;
  strata stratum;
  model case(event='1')=spontaneous induced ;
run;
%done(matched )
%keep(ParameterEstimates)
proc logistic data=infert_logistic;
  model case(event='1')=spontaneous induced / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(tight)
%keep(ParameterEstimates)
proc logistic data=infert_logistic;
  strata stratum;
  model case(event='1')=spontaneous induced / gconv=1e-20 xconv=1e-13 maxiter=60;
run;
%done(matched tight)
%show
