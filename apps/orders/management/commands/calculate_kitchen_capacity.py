"""
Show how busy the kitchen is:

    python manage.py calculate_kitchen_capacity
    python manage.py calculate_kitchen_capacity --limit 90

A station is overloaded when its waiting and cooking dishes add up to more minutes than the limit.
"""

from django.core.management.base import BaseCommand, CommandError

from apps.orders.capacity import kitchen_capacity


def minutes(duration):
    return f"{duration.total_seconds() / 60:.1f} min"


class Command(BaseCommand):
    help = "Show the kitchen queue, the average prep delay and overloaded stations."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=60,
            help="Minutes of work above which a station is overloaded (default: 60).",
        )

    def handle(self, *args, limit, **options):
        if limit < 1:
            raise CommandError("--limit must be at least 1.")

        kitchen = kitchen_capacity(limit)
        self.stdout.write(f"Orders waiting (QUEUED):   {kitchen.queued}")
        self.stdout.write(f"Orders cooking (IN_PREP):  {kitchen.in_prep}, {kitchen.late} late")
        self.stdout.write(f"Kitchen backlog:           {minutes(kitchen.backlog)}")
        self.stdout.write(f"Average prep delay:        {minutes(kitchen.average_delay)}")

        if not kitchen.stations:
            self.stdout.write(self.style.SUCCESS("The kitchen is free."))
            return

        self.stdout.write(f"\nStations (limit {limit} min):")
        for station in kitchen.stations:
            line = f"  {station.name:<20} {station.minutes:>4} min"
            if station.overloaded:
                self.stdout.write(self.style.ERROR(f"{line}  OVERLOADED"))
            else:
                self.stdout.write(line)
        self.stdout.write(f"\nBottleneck: {kitchen.bottleneck.name}")
