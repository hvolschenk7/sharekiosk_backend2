#!/bin/bash

curl -u AtradeUser:Password1 -k https://192.168.8.7:444/brokerapi/api/brokerapi/help > help.html

end_points=("AvailableElectionItemRequest" "AvailableVotingItemRequest" "BookOver" "BrokerMandates" "CashInstructionSave" "ElectionItemSubmission" "EligibilityStatus" "EligibilitySubmission" "EncumbranceSubmission" "InsertUpdateInvestor" "ProvideAccountHoldings" "ProvideTransactions" "TaxValue" "VotingItemSubmission")

for i in "${end_points[@]}"
do
   curl -u AtradeUser:Password1 -k https://192.168.8.7:444/brokerapi/api/brokerapi/help/operations/$i > $i.html
done

