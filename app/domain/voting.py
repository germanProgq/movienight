"""Правила голосования и подсчёт голосов."""

from app.domain.exceptions import NotFoundError, RuleViolationError
from app.domain.night import NightStatus


class Vote:
    """Текущий выбор одного участника."""

    def __init__(self, member_id, nomination_id):
        self.member_id = member_id
        self.nomination_id = nomination_id


class VotingService:
    """Принимает голоса одного вечера, считает их и находит победителя."""

    def __init__(self, night):
        self._night = night

    def cast(self, member, nomination_id):
        """Правило: один участник, один голос."""
        self._require_voting()
        if self._night.get_vote(member.id):
            raise RuleViolationError("Вы уже проголосовали. Голос можно изменить.")
        return self._save_vote(member, nomination_id)

    def change(self, member, nomination_id):
        self._require_voting()
        self._require_vote(member)
        return self._save_vote(member, nomination_id)

    def withdraw(self, member):
        self._require_voting()
        self._require_vote(member)
        self._night.delete_vote(member.id)

    def close(self, member):
        """Закрывает голосование. Если лидер один, он сразу становится победителем."""
        self._night.change_status(member, NightStatus.CLOSED)
        leaders = self.leaders()
        if len(leaders) == 1:
            self._night.set_winner(leaders[0].id)

    def settle_tie(self, member, nomination_id):
        """Правило: при ничьей организатор выбирает только из лидеров."""
        member.require_manager()
        self._require_closed()
        if nomination_id not in {leader.id for leader in self.leaders()}:
            raise RuleViolationError("Выбрать можно только один из фильмов, набравших больше всего голосов.")
        self._night.set_winner(nomination_id)

    def tally(self):
        """Возвращает список кортежей (номинация, число голосов), начиная с лидера."""
        counts = {nomination.id: 0 for nomination in self._night.nominations}
        for vote in self._night.votes:
            counts[vote.nomination_id] += 1
        pairs = [(nomination, counts[nomination.id]) for nomination in self._night.nominations]
        return sorted(pairs, key=lambda pair: pair[1], reverse=True)

    def leaders(self):
        """Фильмы с самым большим числом голосов. При ничьей их несколько."""
        tally = self.tally()
        best = max((count for _, count in tally), default=0)
        return [nomination for nomination, count in tally if count == best and count > 0]

    def results(self):
        """Правило: до конца голосования результаты скрыты от всех."""
        self._require_closed()
        total = len(self._night.votes)
        leader_ids = {leader.id for leader in self.leaders()}
        return {
            "outcome": "winner" if self._night.winner_id else "tie",
            "winner_id": self._night.winner_id,
            "total_votes": total,
            "films": [
                {
                    "nomination": nomination,
                    "votes": count,
                    "percent": round(count / total * 100),
                    "is_leader": nomination.id in leader_ids,
                }
                for nomination, count in self.tally()
            ],
        }

    def _save_vote(self, member, nomination_id):
        nomination = self._night.get_nomination(nomination_id)
        vote = Vote(member.id, nomination.id)
        self._night.put_vote(vote)
        return vote

    def _require_voting(self):
        if self._night.status != NightStatus.VOTING:
            raise RuleViolationError("Голосовать можно, только пока голосование открыто.")

    def _require_closed(self):
        if self._night.status != NightStatus.CLOSED:
            raise RuleViolationError("Результаты появятся, когда организатор закроет голосование.")

    def _require_vote(self, member):
        if not self._night.get_vote(member.id):
            raise NotFoundError("Вы ещё не голосовали.")
