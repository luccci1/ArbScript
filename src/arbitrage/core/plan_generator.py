"""Plan generation and output formatting."""

import json
from decimal import Decimal
from typing import Dict, List, Optional

from ..models.plans import Plan, PlanLeg


class PlanGenerator:
    """Generate and format arbitrage plans for output."""
    
    def __init__(self, default_currency: str = "GBP"):
        self.default_currency = default_currency
    
    def format_plan_for_cli(self, plan: Plan) -> str:
        """Format plan for CLI display."""
        output = []
        output.append("=" * 80)
        output.append(f"ARBITRAGE OPPORTUNITY FOUND")
        output.append("=" * 80)
        output.append(f"Event ID: {plan.event_id}")
        output.append(f"Market: {plan.market}")
        output.append(f"Edge: {plan.edge_percentage:.4f}%")
        output.append(f"ROI: {plan.roi_percentage:.4f}%")
        output.append(f"Total Stake: {plan.stake_total} {self.default_currency}")
        output.append("")
        output.append("STAKING PLAN:")
        output.append("-" * 80)
        output.append(f"{'Outcome':<10} {'Book':<15} {'Price':<8} {'Stake':<12} {'Payout':<12}")
        output.append("-" * 80)
        
        for leg in plan.legs:
            output.append(
                f"{leg.outcome:<10} {leg.book:<15} {leg.quoted_price:<8.3f} "
                f"{leg.stake_native:<12.2f} {leg.expected_payout:<12.2f}"
            )
        
        output.append("-" * 80)
        output.append("")
        
        return "\n".join(output)
    
    def format_plan_for_json(self, plan: Plan) -> Dict:
        """Format plan for JSON output."""
        return {
            "plan_id": plan.plan_id,
            "event_id": plan.event_id,
            "market": plan.market,
            "edge_percentage": float(plan.edge_percentage),
            "roi_percentage": float(plan.roi_percentage),
            "stake_total": float(plan.stake_total),
            "currency": self.default_currency,
            "legs": [
                {
                    "outcome": leg.outcome,
                    "book": leg.book,
                    "quoted_price": float(leg.quoted_price),
                    "net_price": float(leg.net_price),
                    "stake": float(leg.stake),
                    "stake_native": float(leg.stake_native),
                    "currency": leg.currency,
                    "expected_payout": float(leg.expected_payout),
                    "fx_rate": float(leg.fx_rate)
                }
                for leg in plan.legs
            ],
            "created_at": plan.created_at.isoformat() if plan.created_at else None
        }
    
    def format_plan_for_telegram(self, plan: Plan) -> str:
        """Format plan for Telegram message."""
        message = f"🎯 *ARBITRAGE FOUND*\n\n"
        message += f"📊 *Event:* {plan.event_id}\n"
        message += f"🏆 *Market:* {plan.market}\n"
        message += f"💰 *Edge:* {plan.edge_percentage:.4f}%\n"
        message += f"📈 *ROI:* {plan.roi_percentage:.4f}%\n"
        message += f"💵 *Total Stake:* {plan.stake_total} {self.default_currency}\n\n"
        message += "*Staking Plan:*\n"
        
        for leg in plan.legs:
            message += f"• {leg.outcome} @ {leg.book}: {leg.stake_native:.2f} {leg.currency}\n"
        
        return message
    
    def format_plan_for_slack(self, plan: Plan) -> Dict:
        """Format plan for Slack message."""
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🎯 Arbitrage Opportunity Found"
                }
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Event:* {plan.event_id}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Market:* {plan.market}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Edge:* {plan.edge_percentage:.4f}%"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*ROI:* {plan.roi_percentage:.4f}%"
                    }
                ]
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Total Stake:* {plan.stake_total} {self.default_currency}"
                }
            }
        ]
        
        # Add staking plan
        staking_text = "*Staking Plan:*\n"
        for leg in plan.legs:
            staking_text += f"• {leg.outcome} @ {leg.book}: {leg.stake_native:.2f} {leg.currency}\n"
        
        blocks.append({
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": staking_text
            }
        })
        
        return {
            "blocks": blocks,
            "attachments": [
                {
                    "color": "good",
                    "fields": [
                        {
                            "title": "Plan ID",
                            "value": plan.plan_id,
                            "short": True
                        }
                    ]
                }
            ]
        }
    
    def validate_plan(self, plan: Plan) -> List[str]:
        """Validate a plan and return any issues found."""
        issues = []
        
        # Check minimum stakes
        for leg in plan.legs:
            if leg.stake < leg.min_stake:
                issues.append(f"Stake {leg.stake} below minimum {leg.min_stake} for {leg.book}")
        
        # Check edge percentage
        if plan.edge_percentage < Decimal("0.001"):  # 0.1%
            issues.append(f"Edge percentage {plan.edge_percentage}% too low")
        
        # Check for negative ROI
        if plan.roi_percentage < Decimal("0"):
            issues.append(f"Negative ROI: {plan.roi_percentage}%")
        
        # Check for missing legs
        if len(plan.legs) < 2:
            issues.append("Plan must have at least 2 legs")
        
        return issues


