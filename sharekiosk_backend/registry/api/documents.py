import coreapi
import coreschema
from django.conf import settings


class RegistryDocument(coreapi.Document):
    """ Registry API endpoints. See /docs/endpoint_docs/help.html for details """

    def __init__(self):
        registry_url = (
            # TODO: Switch to HTTPS once 4AX applications have been migrated to new servers
            f"http://{settings.REGISTRY_API_HOST}:{settings.REGISTRY_API_PORT}"
            f"{settings.REGISTRY_API_ENDPOINT}"
        )
        super().__init__(
            title="4AX registry API",
            url=f"{registry_url}/",
            content={
                "GetAuthorization": coreapi.Link(
                    url=f"{registry_url}/users/auth",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="login",
                            required=True,
                            location="form",
                            schema=coreschema.String(),
                            description="User login.",
                        ),
                        coreapi.Field(
                            name="password",
                            required=True,
                            location="form",
                            schema=coreschema.String(),
                            description="User password.",
                        ),
                    ],
                    description="Obtain a fresh authentication token using the credentials provided.",
                ),
                "GetUserInfo": coreapi.Link(
                    url=f"{registry_url}/users/self",
                    action="get",
                    description="Obtain user ID and role information.",
                ),
                "GetAccounts": coreapi.Link(
                    url=f"{registry_url}/accounts",
                    action="get",
                    description="Get a list of available accounts.",
                ),
                "GetPositions": coreapi.Link(
                    url=f"{registry_url}/positions",
                    action="get",
                    fields=[
                        coreapi.Field(
                            name="accounts",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Limit list of positions to these accounts. Array of account ids. Will show "
                            "positions only for listed accounts.",
                        ),
                        coreapi.Field(
                            name="securities",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Array of security IDs. Will show positions only for listed securities.",
                        ),
                        coreapi.Field(
                            name="security_holder_id",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Filter by security holder ID.",
                        ),
                        coreapi.Field(
                            name="authorized_user_id",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to.",
                        ),
                    ],
                    description="Contains full details of registry client holdings, both cash and securities, by "
                    "client / broker (Account).",
                ),
                "GetTransactions": coreapi.Link(
                    url=f"{registry_url}/transactions",
                    action="get",
                    fields=[
                        coreapi.Field(
                            name="account",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The client account ID number assigned by the registry.",
                        ),
                        coreapi.Field(
                            name="authorized_user",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to.",
                        ),
                    ],
                    description="Contains full details of registry client processed transactions by "
                    "client / broker / security.",
                ),
                "CreateUpdateClient": coreapi.Link(
                    url=f"{registry_url}/InsertUpdateInvestor",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="ClientID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The client account ID number assigned by the registry.",
                        ),
                        coreapi.Field(
                            name="Account",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Account identifier issued by the registry.",
                        ),
                        coreapi.Field(
                            name="BrokerID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to.",
                        ),
                        coreapi.Field(
                            name="ClientType",
                            required=False,
                            location="form",
                            schema=coreschema.String(min_length=1, max_length=1),
                            description="Type of client. I = Individual; C = Corporate",
                        ),
                        coreapi.Field(
                            name="ClientGroupCode",
                            required=False,
                            location="form",
                            schema=coreschema.String(min_length=1, max_length=1),
                            description="Account level identifier provided by Broker, used by Exchange to determine "
                            "broker fee structure. P = Private; R = Retail; I = Institution.",
                        ),
                        coreapi.Field(
                            name="FirstName",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client. Not Required for ClientType 'C'.",
                        ),
                        coreapi.Field(
                            name="Surname",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client. For ClientType 'C' = Company Name.",
                        ),
                        coreapi.Field(
                            name="ContactPerson",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Only applicable for ClientType 'C'.",
                        ),
                        coreapi.Field(
                            name="DateOfBirth",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client. Not Required for ClientType 'C'.",
                        ),
                        coreapi.Field(
                            name="IdentificationType",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="I = ID Document; R = Registration; P = Passport.",
                        ),
                        coreapi.Field(
                            name="IdentitificationNumber",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client. For ClientType 'C' = Company registration number.",
                        ),
                        coreapi.Field(
                            name="Nationality",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client. Not Required for ClientType 'C'.",
                        ),
                        coreapi.Field(
                            name="ResidentStatus",
                            required=False,
                            location="form",
                            schema=coreschema.String(min_length=1, max_length=1),
                            description="Of the affected client. Not Required for ClientType 'C'. R = Resident;"
                            "N = Non Resident.",
                        ),
                        coreapi.Field(
                            name="ResidentialAddressLine1",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="ResidentialAddressLine2",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="ResidentialAddressLine3",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="ResidentialCity",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="ResidentialPostalCode",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="PostalAddressLine1",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="PostalAddressLine2",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="PostalAddressLine3",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="PostalCity",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="PostalCode",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="CountryOfDomicile",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="Email",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="Cell",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                        coreapi.Field(
                            name="FICACompliant",
                            required=False,
                            location="form",
                            schema=coreschema.String(min_length=1, max_length=1),
                            description="As determined by the brokerage as an accountable institution. Y; N.",
                        ),
                        coreapi.Field(
                            name="DWTExcemptCd",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Dividend withholding tax exemption code.",
                        ),
                        coreapi.Field(
                            name="DWTOverridePerc",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Dividend withholding tax override percentage.",
                        ),
                        coreapi.Field(
                            name="IWTExemptCd",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Interest withholding tax exemption code.",
                        ),
                        coreapi.Field(
                            name="IWTOverridePerc",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Interest withholding tax override percentage.",
                        ),
                        coreapi.Field(
                            name="TaxID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Of the affected client.",
                        ),
                    ],
                    description="Create / update client allows for the submission of data to enable the creation of a"
                    "new Registry Client account, the updating of an existing client account as well as"
                    "the linking of an existing client account to a new broker.",
                ),
                "CashInstructionSave": coreapi.Link(
                    url=f"{registry_url}/CashInstructionSave",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="ClientID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The client account ID number assigned by the registry.",
                        ),
                        coreapi.Field(
                            name="Account",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Account identifier issued by the registry.",
                        ),
                        coreapi.Field(
                            name="BrokerID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to.",
                        ),
                        coreapi.Field(
                            name="BrokerRepID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the Broker Representative associated with "
                            "the instruction.",
                        ),
                        coreapi.Field(
                            name="InstructionType",
                            required=False,
                            location="form",
                            schema=coreschema.String(min_length=1, max_length=1),
                            description="Indicates whether the instruction is for a deposit or a withdrawal. 1; 2.",
                        ),
                        coreapi.Field(
                            name="DepositDate",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Indicates date of deposit. Only required for 'deposit' instructions.",
                        ),
                        coreapi.Field(
                            name="DepRefNo",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Indicates the deposit reference number used. Only required for "
                            "'deposit' instructions.",
                        ),
                        coreapi.Field(
                            name="DepositAmt",
                            required=False,
                            location="form",
                            schema=coreschema.Number(),
                            description="Indicates the amount. Only required for 'deposit' instructions.",
                        ),
                        coreapi.Field(
                            name="WithdrawalAmt",
                            required=False,
                            location="form",
                            schema=coreschema.Number(),
                            description="Indicates the amount. Only required for 'withdrawal' instructions.",
                        ),
                    ],
                    description="",
                ),
            },
        )
