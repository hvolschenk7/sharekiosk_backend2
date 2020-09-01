from wtfix.protocol.fix._44.tags import Tag as TagFIX44


class Tag(TagFIX44):
    """Custom Argo tags"""

    ManualOrderIndicator = 1028
    MatchAlgorithm = 1142
    EventTime = 1145
    UnitOfMeasureQty = 1147
    SecurityGroup = 1151
    ClosePrice = 1160
    IopPrice = 1164

    DerivativeSecurityIDGroup = 1215
    DerivativeSecurityID = 1216
    DerivativeSecurityIDSource = 1217
    SourceID = 1218

    Underlying = 6937

    TickSizeNumerator = 9901
    TickSizeDenominator = 9902
    TickValue = 9903
    Exercise = 9905
    HostNumerator = 9911
    HostDenominator = 9912
    LogicalDenominator = 9913
    PriceFormat = 9914
    QtyDenominator = 9917

    InstrumentFilterOptions = 9951
    Channel = 9952
    OrderTypes = 9953
    MarketScheduleID = 9954
    PriceScheduleID = 9955
    OHLCInterval = 9956
    OHLCIntervalType = 9957
    HMDFromTime = 9958
    HMDToTime = 9959
    HistMDType = 9960
    IsLast = 9961

    OrderHistoryTag = 10037
    OrderUserData = 10038
    OrderFlags = 10041
    HRSendTime = 10043
    Denominator = 10046
    MaturityLabel = 10066
    NewsChannel = 10080
    NewsHeadline = 10081
    RestrictedShares = 10126
    DirectorTrade = 10150
    IPOprice = 10192
    Remark = 10196
    ReferencePrice = 10197
    IndustrySector = 10198
    TransferSecretary = 10199
    ClosedPeriod = 10200
    ClosePriceFlag = (
        10212  # 'ClosePrice' according to Argo, which would make it a duplicate of 1160
    )
    HighLimitPrice = 10213
    LowLimitPrice = 10214
    CallAuctionStateCode = 10219
    ClientAppVersion = 10222
    RoundLot = 10561

    InstrumentExpired = 16458
